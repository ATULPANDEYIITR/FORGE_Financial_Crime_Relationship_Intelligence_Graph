"""FastAPI application exposing storage and explainable graph analysis."""

from __future__ import annotations

import hmac
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles

from forge.analysis import RelationshipAnalyzer
from forge.config import Settings
from forge.schemas import EntityCreate, EntityOut, TransactionCreate, TransactionOut
from forge.storage import DuplicateRecordError, Storage


def create_app(settings: Settings | None = None, storage: Storage | None = None) -> FastAPI:
    config = settings or Settings.from_env()
    repository = storage or Storage(config.database_path)
    analyzer = RelationshipAnalyzer(config)

    app = FastAPI(
        title="FORGE Financial Crime Relationship Intelligence Graph",
        description=(
            "A local-first, explainable graph-analysis service. Signals are investigative "
            "leads only and must not be treated as determinations of financial crime."
        ),
        version="0.2.0",
    )
    app.state.settings = config
    app.state.storage = repository
    app.state.analyzer = analyzer
    static_dir = Path(__file__).with_name("static")
    app.mount("/assets", StaticFiles(directory=static_dir), name="assets")
    documented_api_key = APIKeyHeader(name="X-API-Key", auto_error=False)
    secured = [Depends(documented_api_key)]

    @app.middleware("http")
    async def api_key_guard(request: Request, call_next: Any) -> Any:
        request_id = uuid.uuid4().hex
        request.state.request_id = request_id
        unauthorized = (
            config.api_key
            and request.url.path.startswith("/api/v1/")
            and request.url.path != "/api/v1/health"
            and not hmac.compare_digest(
                request.headers.get("x-api-key", ""), config.api_key
            )
        )
        if unauthorized:
            response = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Valid X-API-Key header required"},
                headers={"WWW-Authenticate": "ApiKey"},
            )
        else:
            response = await call_next(request)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
        if request.url.path == "/" or request.url.path.startswith("/assets/"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; "
                "connect-src 'self'; img-src 'self' data:; font-src 'self'; "
                "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
            )
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/", include_in_schema=False, tags=["workbench"])
    def analyst_workbench() -> FileResponse:
        return FileResponse(static_dir / "index.html", media_type="text/html")

    def analysis_snapshot(subject_entity_id: str | None = None) -> dict[str, Any]:
        source = repository.read_analysis_snapshot(
            entity_limit=config.max_graph_nodes,
            transaction_limit=config.max_analysis_transactions,
            subject_entity_id=subject_entity_id,
        )
        snapshot = analyzer.analyze(source["entities"], source["transactions"])
        snapshot["source_entities"] = source["entities"]
        snapshot["source_transactions"] = source["transactions"]
        snapshot["source_entity_count"] = source["entity_count"]
        snapshot["source_transaction_count"] = source["transaction_count"]
        snapshot["entity_window_truncated"] = source["entities_truncated"]
        snapshot["transaction_window_truncated"] = source["transactions_truncated"]
        snapshot["subject_entity"] = source["subject"]
        return snapshot

    def analysis_is_truncated(snapshot: dict[str, Any]) -> bool:
        return (
            snapshot["graph_truncated"]
            or snapshot["entity_window_truncated"]
            or snapshot["transaction_window_truncated"]
        )

    @app.get("/api/v1/health", tags=["operations"])
    def health() -> JSONResponse:
        try:
            database_ok = repository.check()
        except Exception:
            database_ok = False
        payload = {
            "status": "ok" if database_ok else "degraded",
            "database": "ok" if database_ok else "unavailable",
            "timestamp": datetime.now(UTC).isoformat(),
        }
        return JSONResponse(status_code=200 if database_ok else 503, content=payload)

    @app.post(
        "/api/v1/entities",
        response_model=EntityOut,
        status_code=201,
        tags=["entities"],
        dependencies=secured,
    )
    def create_entity(item: EntityCreate, request: Request) -> dict[str, Any]:
        try:
            return repository.create_entity(item, request_id=request.state.request_id)
        except DuplicateRecordError as exc:
            raise HTTPException(status_code=409, detail="entity_id already exists") from exc

    @app.get(
        "/api/v1/entities",
        response_model=list[EntityOut],
        tags=["entities"],
        dependencies=secured,
    )
    def list_entities(
        limit: int = Query(default=200, ge=1, le=1000),
        offset: int = Query(default=0, ge=0, le=1_000_000),
    ) -> list[dict[str, Any]]:
        return repository.list_entities(limit=limit, offset=offset)

    @app.get(
        "/api/v1/entities/{entity_id}",
        response_model=EntityOut,
        tags=["entities"],
        dependencies=secured,
    )
    def get_entity(entity_id: str) -> dict[str, Any]:
        item = repository.get_entity(entity_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Entity not found")
        return item

    @app.post(
        "/api/v1/transactions",
        response_model=TransactionOut,
        status_code=201,
        tags=["transactions"],
        dependencies=secured,
    )
    def create_transaction(item: TransactionCreate, request: Request) -> dict[str, Any]:
        if repository.get_entity(item.from_entity_id) is None:
            raise HTTPException(status_code=404, detail="Source entity not found")
        if repository.get_entity(item.to_entity_id) is None:
            raise HTTPException(status_code=404, detail="Destination entity not found")
        try:
            return repository.create_transaction(item, request_id=request.state.request_id)
        except DuplicateRecordError as exc:
            raise HTTPException(status_code=409, detail="transaction_id already exists") from exc

    @app.get(
        "/api/v1/transactions",
        response_model=list[TransactionOut],
        tags=["transactions"],
        dependencies=secured,
    )
    def list_transactions(
        limit: int = Query(default=200, ge=1, le=1000),
        offset: int = Query(default=0, ge=0, le=1_000_000),
    ) -> list[dict[str, Any]]:
        return repository.list_transactions(limit=limit, offset=offset)

    @app.get("/api/v1/audit-events", tags=["operations"], dependencies=secured)
    def list_audit_events(
        limit: int = Query(default=200, ge=1, le=1000),
        offset: int = Query(default=0, ge=0, le=1_000_000),
    ) -> dict[str, Any]:
        page = repository.read_audit_events(limit=limit, offset=offset)
        items = page["items"]
        return {
            "total_events": page["total_events"],
            "returned": len(items),
            "limit": limit,
            "offset": offset,
            "items": items,
        }

    @app.get("/api/v1/analytics/summary", tags=["analysis"], dependencies=secured)
    def analytics_summary() -> dict[str, Any]:
        snapshot = analysis_snapshot()
        return {
            "entities": snapshot["source_entity_count"],
            "transactions": snapshot["source_transaction_count"],
            "analyzed_transactions": snapshot["analyzed_transaction_count"],
            "relationships": snapshot["relationship_count"],
            "graph_transactions": snapshot["graph_transaction_count"],
            "graph_truncated": snapshot["graph_truncated"],
            "alerts": len(snapshot["alerts"]),
            "analysis_truncated": analysis_is_truncated(snapshot),
            "signal_notice": "Signals are leads for human review, not proof of wrongdoing.",
        }

    @app.get("/api/v1/alerts", tags=["analysis"], dependencies=secured)
    def list_alerts(min_score: int = Query(default=0, ge=0, le=100)) -> dict[str, Any]:
        snapshot = analysis_snapshot()
        alerts = [item for item in snapshot["alerts"] if item["score"] >= min_score]
        return {
            "count": len(alerts),
            "analysis_window_transactions": snapshot["analyzed_transaction_count"],
            "analysis_truncated": analysis_is_truncated(snapshot),
            "items": alerts,
        }

    @app.get("/api/v1/graph", tags=["analysis"], dependencies=secured)
    def graph_data(
        node_limit: int = Query(default=200, ge=1, le=1000),
        edge_limit: int = Query(default=1000, ge=1, le=5000),
    ) -> dict[str, Any]:
        snapshot = analysis_snapshot()
        graph = snapshot["graph"]
        effective_node_limit = min(node_limit, config.max_graph_nodes)
        effective_edge_limit = min(edge_limit, config.max_graph_edges)
        selected_nodes = sorted(
            graph.nodes,
            key=lambda item: (-snapshot["risk_scores"].get(item, 0), item),
        )[:effective_node_limit]
        selected = set(selected_nodes)
        edges = [
            {
                "source": source,
                "target": target,
                "transaction_ids": graph[source][target].get("transaction_ids", []),
                "transaction_count": len(graph[source][target].get("transaction_ids", [])),
            }
            for source, target in sorted(graph.edges())
            if source in selected and target in selected
        ][:effective_edge_limit]
        entities = {item["entity_id"]: item for item in snapshot["source_entities"]}
        return {
            "nodes": [
                {
                    "id": entity_id,
                    "label": entities[entity_id]["name"],
                    "entity_type": entities[entity_id]["entity_type"],
                    "risk_score": snapshot["risk_scores"].get(entity_id, 0),
                }
                for entity_id in selected_nodes
                if entity_id in entities
            ],
            "edges": edges,
            "truncated": (
                graph.number_of_nodes() > effective_node_limit
                or graph.number_of_edges() > effective_edge_limit
                or analysis_is_truncated(snapshot)
            ),
        }

    @app.get("/api/v1/investigations/{entity_id}", tags=["analysis"], dependencies=secured)
    def investigate(
        entity_id: str,
        request: Request,
        hops: int = Query(default=1, ge=1, le=2),
        transaction_limit: int = Query(default=200, ge=1, le=1000),
    ) -> dict[str, Any]:
        snapshot = analysis_snapshot(subject_entity_id=entity_id)
        entity = snapshot["subject_entity"]
        if entity is None:
            raise HTTPException(status_code=404, detail="Entity not found")
        graph = snapshot["graph"]
        undirected = graph.to_undirected()
        connected = nx_neighborhood(undirected, entity_id, hops) if entity_id in undirected else set()
        connected.add(entity_id)
        all_entities = {
            item["entity_id"]: item for item in snapshot["source_entities"]
        }
        all_entities.setdefault(entity_id, entity)
        matched_transactions = [
            item
            for item in snapshot["source_transactions"]
            if item["from_entity_id"] in connected or item["to_entity_id"] in connected
        ]
        transactions = matched_transactions[:transaction_limit]
        transaction_window_truncated = snapshot["transaction_window_truncated"]
        alerts = [
            item for item in snapshot["alerts"] if set(item["entity_ids"]).intersection(connected)
        ]
        repository.record_investigation_view(entity_id, request.state.request_id)
        return {
            "subject": entity,
            "connected_entities": [all_entities[item] for item in sorted(connected) if item in all_entities],
            "transactions": transactions,
            "transactions_matched_in_window": len(matched_transactions),
            "transactions_returned": len(transactions),
            "transactions_truncated": (
                len(matched_transactions) > transaction_limit or transaction_window_truncated
            ),
            "transaction_window_truncated": transaction_window_truncated,
            "alerts": alerts,
            "risk_score": snapshot["risk_scores"].get(entity_id, 0),
            "hops": hops,
            "analysis_truncated": analysis_is_truncated(snapshot),
            "notice": "Risk scores are rule-based triage aids and are not probability estimates.",
        }

    return app


def nx_neighborhood(graph: Any, entity_id: str, hops: int) -> set[str]:
    """Return bounded graph neighbourhood without exposing graph internals."""
    import networkx as nx

    return set(nx.single_source_shortest_path_length(graph, entity_id, cutoff=hops))


app = create_app()
