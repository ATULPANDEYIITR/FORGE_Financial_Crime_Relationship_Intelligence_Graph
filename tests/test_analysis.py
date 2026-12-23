from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from forge.analysis import RelationshipAnalyzer
from forge.config import Settings


def entity(entity_id: str) -> dict[str, str]:
    return {"entity_id": entity_id, "name": entity_id, "entity_type": "account"}


def transaction(tx_id: str, source: str, target: str, amount: str, minutes: int) -> dict[str, object]:
    base = datetime(2026, 1, 1, tzinfo=UTC)
    return {
        "transaction_id": tx_id,
        "from_entity_id": source,
        "to_entity_id": target,
        "amount": Decimal(amount),
        "currency": "INR",
        "occurred_at": base + timedelta(minutes=minutes),
        "status": "posted",
    }


def test_identifies_velocity_hubs_and_short_cycles() -> None:
    entities = [entity(item) for item in ["A", "B", "C", "D", "E", "F"]]
    transactions = [
        transaction("1", "A", "B", "10", 0),
        transaction("2", "B", "C", "10", 2),
        transaction("3", "C", "A", "10", 4),
        transaction("4", "A", "D", "10", 6),
        transaction("5", "A", "E", "10", 8),
        transaction("6", "A", "F", "10", 10),
    ]
    snapshot = RelationshipAnalyzer(Settings()).analyze(entities, transactions)
    signals = {item["signal"] for item in snapshot["alerts"]}
    assert "SHORT_CIRCULAR_FLOW" in signals
    cycle_alert = next(item for item in snapshot["alerts"] if item["signal"] == "SHORT_CIRCULAR_FLOW")
    assert len(cycle_alert["transaction_ids"]) == 3
    assert "HIGH_TRANSACTION_VELOCITY" in signals
    velocity_alert = next(item for item in snapshot["alerts"] if item["signal"] == "HIGH_TRANSACTION_VELOCITY")
    assert len(velocity_alert["transaction_ids"]) >= 5
    hub_alert = next(item for item in snapshot["alerts"] if item["signal"] == "SHARED_COUNTERPARTY_HUB")
    assert len(hub_alert["transaction_ids"]) >= 4
    assert "SHARED_COUNTERPARTY_HUB" in signals
    assert snapshot["risk_scores"]["A"] > 0


def test_pending_transactions_are_excluded_from_signals() -> None:
    item = transaction("1", "A", "B", "500000", 0)
    item["status"] = "pending"
    snapshot = RelationshipAnalyzer(Settings()).analyze([entity("A"), entity("B")], [item])
    assert snapshot["alerts"] == []
    assert snapshot["relationship_count"] == 0


def test_risk_scores_are_capped_at_one_hundred() -> None:
    entities = [entity(item) for item in ["A", "B", "C", "D", "E", "F"]]
    transactions = [
        transaction("1", "A", "B", "200000", 0),
        transaction("2", "A", "C", "200000", 2),
        transaction("3", "A", "D", "200000", 4),
        transaction("4", "A", "E", "200000", 6),
        transaction("5", "A", "F", "200000", 8),
    ]
    snapshot = RelationshipAnalyzer(Settings()).analyze(entities, transactions)
    assert snapshot["risk_scores"]["A"] == 100


def test_graph_edge_cap_is_enforced_and_reported() -> None:
    entities = [entity(item) for item in ["A", "B", "C"]]
    transactions = [
        transaction("1", "A", "B", "10", 0),
        transaction("2", "B", "C", "10", 1),
    ]
    snapshot = RelationshipAnalyzer(Settings(max_graph_edges=1)).analyze(entities, transactions)

    assert snapshot["relationship_count"] == 1
    assert snapshot["graph_truncated"] is True
    assert snapshot["analyzed_transaction_count"] == 2
    assert snapshot["graph_transaction_count"] == 1
