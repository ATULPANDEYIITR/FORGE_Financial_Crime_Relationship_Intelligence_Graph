"""Bounded, transparent relationship and transaction signal analysis."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal
from itertools import islice
from typing import Any

import networkx as nx

from forge.config import Settings


class RelationshipAnalyzer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def analyze(
        self, entities: list[dict[str, Any]], transactions: list[dict[str, Any]]
    ) -> dict[str, Any]:
        graph = nx.DiGraph()
        entity_by_id = {item["entity_id"]: item for item in entities}
        graph.add_nodes_from(entity_by_id)
        entity_events: dict[str, list[datetime]] = defaultdict(list)
        alerts: list[dict[str, Any]] = []
        analyzed_transaction_count = 0

        for item in transactions:
            if item["status"] != "posted":
                continue
            source = item["from_entity_id"]
            target = item["to_entity_id"]
            if source not in entity_by_id or target not in entity_by_id:
                continue
            analyzed_transaction_count += 1
            if graph.has_edge(source, target):
                graph[source][target]["transaction_ids"].append(item["transaction_id"])
            else:
                graph.add_edge(source, target, transaction_ids=[item["transaction_id"]])
            timestamp = self._timestamp(item["occurred_at"])
            entity_events[source].append(timestamp)
            entity_events[target].append(timestamp)
            amount = Decimal(item["amount"])
            if amount >= self.settings.high_value_threshold:
                alerts.append(
                    self._alert(
                        alert_id=f"high-value:{item['transaction_id']}",
                        signal="HIGH_VALUE_TRANSACTION",
                        score=25,
                        entity_ids=[source, target],
                        transaction_ids=[item["transaction_id"]],
                        explanation=(
                            f"Posted transaction amount meets the configured nominal threshold "
                            f"of {self.settings.high_value_threshold} {item['currency']}."
                        ),
                    )
                )

        for entity_id, timestamps in entity_events.items():
            ordered = sorted(timestamps)
            left = 0
            for right, current in enumerate(ordered):
                while (current - ordered[left]).total_seconds() > self.settings.velocity_window_seconds:
                    left += 1
                if right - left + 1 >= self.settings.velocity_count:
                    alerts.append(
                        self._alert(
                            alert_id=f"velocity:{entity_id}",
                            signal="HIGH_TRANSACTION_VELOCITY",
                            score=20,
                            entity_ids=[entity_id],
                            transaction_ids=[],
                            explanation=(
                                f"Entity participated in at least {self.settings.velocity_count} "
                                f"posted transactions within {self.settings.velocity_window_seconds} seconds."
                            ),
                        )
                    )
                    break

        undirected = graph.to_undirected()
        for entity_id, neighbours in undirected.adjacency():
            degree = len(neighbours)
            if degree >= self.settings.high_degree_threshold:
                alerts.append(
                    self._alert(
                        alert_id=f"counterparties:{entity_id}",
                        signal="SHARED_COUNTERPARTY_HUB",
                        score=15,
                        entity_ids=[entity_id],
                        transaction_ids=[],
                        explanation=(
                            f"Entity is directly connected to {degree} distinct counterparties; "
                            "this is a relationship signal, not a finding of wrongdoing."
                        ),
                    )
                )

        cycles = islice(nx.simple_cycles(graph, length_bound=4), 100)
        for cycle in cycles:
            if len(cycle) < 2:
                continue
            cycle_transactions = sorted(
                {
                    transaction_id
                    for index, source in enumerate(cycle)
                    for transaction_id in graph[source][cycle[(index + 1) % len(cycle)]]
                    .get("transaction_ids", [])
                }
            )
            alerts.append(
                self._alert(
                    alert_id="cycle:" + ":".join(cycle),
                    signal="SHORT_CIRCULAR_FLOW",
                    score=30,
                    entity_ids=cycle,
                    transaction_ids=cycle_transactions,
                    explanation=(
                        "A directed cycle of two to four entities exists in posted transaction "
                        "relationships. Review timing, purpose, and source evidence."
                    ),
                )
            )

        alerts = self._deduplicate_alerts(alerts)
        risk_scores: dict[str, int] = {entity_id: 0 for entity_id in entity_by_id}
        for alert in alerts:
            for entity_id in alert["entity_ids"]:
                if entity_id in risk_scores:
                    risk_scores[entity_id] = min(100, risk_scores[entity_id] + alert["score"])
        for alert in alerts:
            related_scores = [risk_scores[item] for item in alert["entity_ids"] if item in risk_scores]
            alert["highest_related_entity_score"] = max(related_scores, default=0)

        return {
            "entity_count": graph.number_of_nodes(),
            "relationship_count": graph.number_of_edges(),
            "analyzed_transaction_count": analyzed_transaction_count,
            "alerts": sorted(alerts, key=lambda item: (-item["score"], item["alert_id"])),
            "risk_scores": risk_scores,
            "graph": graph,
        }

    @staticmethod
    def _timestamp(value: str | datetime) -> datetime:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)

    @staticmethod
    def _alert(
        *,
        alert_id: str,
        signal: str,
        score: int,
        entity_ids: list[str],
        transaction_ids: list[str],
        explanation: str,
    ) -> dict[str, Any]:
        return {
            "alert_id": alert_id,
            "signal": signal,
            "score": score,
            "entity_ids": sorted(set(entity_ids)),
            "transaction_ids": transaction_ids,
            "explanation": explanation,
        }

    @staticmethod
    def _deduplicate_alerts(alerts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        unique: dict[str, dict[str, Any]] = {}
        for alert in alerts:
            unique.setdefault(alert["alert_id"], alert)
        return list(unique.values())
