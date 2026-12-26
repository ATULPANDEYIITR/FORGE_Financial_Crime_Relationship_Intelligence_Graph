from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from forge.api import create_app
from forge.cli import seed_demo_data
from forge.config import Settings
from forge.schemas import EntityCreate
from forge.storage import Storage


def make_client(tmp_path, api_key: str | None = None) -> TestClient:
    settings = Settings(database_path=str(tmp_path / "test.db"), api_key=api_key)
    return TestClient(create_app(settings=settings, storage=Storage(settings.database_path)))


def entity_payload(entity_id: str) -> dict[str, str]:
    return {"entity_id": entity_id, "name": f"Entity {entity_id}", "entity_type": "account"}


def transaction_payload(transaction_id: str, source: str, target: str) -> dict[str, object]:
    return {
        "transaction_id": transaction_id,
        "from_entity_id": source,
        "to_entity_id": target,
        "amount": "150000.25",
        "currency": "INR",
        "occurred_at": datetime.now(UTC).isoformat(),
        "channel": "test",
    }


def test_create_entities_and_transaction_then_analyze(tmp_path) -> None:
    client = make_client(tmp_path)
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.post("/api/v1/entities", json=entity_payload("A-1")).status_code == 201
    assert client.post("/api/v1/entities", json=entity_payload("B-1")).status_code == 201
    assert client.post(
        "/api/v1/transactions", json=transaction_payload("T-1", "A-1", "B-1")
    ).status_code == 201

    summary = client.get("/api/v1/analytics/summary").json()
    assert summary["entities"] == 2
    assert summary["transactions"] == 1
    alerts = client.get("/api/v1/alerts").json()["items"]
    assert any(item["signal"] == "HIGH_VALUE_TRANSACTION" for item in alerts)
    investigation = client.get("/api/v1/investigations/A-1").json()
    assert investigation["subject"]["entity_id"] == "A-1"
    assert investigation["risk_score"] > 0


def test_duplicate_entity_and_transaction_are_conflicts(tmp_path) -> None:
    client = make_client(tmp_path)
    client.post("/api/v1/entities", json=entity_payload("A-1"))
    assert client.post("/api/v1/entities", json=entity_payload("A-1")).status_code == 409
    client.post("/api/v1/entities", json=entity_payload("B-1"))
    payload = transaction_payload("T-1", "A-1", "B-1")
    assert client.post("/api/v1/transactions", json=payload).status_code == 201
    assert client.post("/api/v1/transactions", json=payload).status_code == 409


def test_missing_entity_is_not_accepted_for_transaction(tmp_path) -> None:
    client = make_client(tmp_path)
    response = client.post(
        "/api/v1/transactions", json=transaction_payload("T-1", "MISSING", "OTHER")
    )
    assert response.status_code == 404


def test_invalid_and_unbounded_inputs_are_rejected(tmp_path) -> None:
    client = make_client(tmp_path)
    bad = entity_payload("contains spaces")
    assert client.post("/api/v1/entities", json=bad).status_code == 422
    assert client.get("/api/v1/entities?limit=1001").status_code == 422
    assert client.get("/api/v1/entities?offset=-1").status_code == 422
    assert client.get("/api/v1/transactions?offset=1000001").status_code == 422
    assert client.get("/api/v1/graph?edge_limit=5001").status_code == 422
    assert client.get("/api/v1/investigations/A-1?transaction_limit=1001").status_code == 422


def test_api_key_protects_data_routes_but_health_remains_available(tmp_path) -> None:
    client = make_client(tmp_path, api_key="test-secret-key-with-at-least-thirty-two-characters")
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/entities").status_code == 401
    assert client.get("/api/v1/audit-events").status_code == 401
    assert client.get("/api/v1/entities", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get(
        "/api/v1/entities", headers={"X-API-Key": "test-secret-key-with-at-least-thirty-two-characters"}
    ).status_code == 200


def test_transaction_is_persisted_between_app_instances(tmp_path) -> None:
    database = tmp_path / "persistent.db"
    settings = Settings(database_path=str(database))
    first = TestClient(create_app(settings=settings, storage=Storage(str(database))))
    first.post("/api/v1/entities", json=entity_payload("A-1"))
    first.post("/api/v1/entities", json=entity_payload("B-1"))
    first.post("/api/v1/transactions", json=transaction_payload("T-1", "A-1", "B-1"))

    second = TestClient(create_app(settings=settings))
    assert second.get("/api/v1/analytics/summary").json()["transactions"] == 1


def test_transaction_rejects_self_transfer_and_unknown_fields(tmp_path) -> None:
    client = make_client(tmp_path)
    client.post("/api/v1/entities", json=entity_payload("A-1"))
    payload = transaction_payload("T-1", "A-1", "A-1")
    assert client.post("/api/v1/transactions", json=payload).status_code == 422
    bad_entity = {**entity_payload("B-1"), "unexpected": "value"}
    assert client.post("/api/v1/entities", json=bad_entity).status_code == 422


def test_storage_supports_shared_in_memory_databases() -> None:
    storage = Storage(":memory:")
    storage.create_entity(EntityCreate(entity_id="MEM-1", name="In memory"))
    assert storage.get_entity("MEM-1")["name"] == "In memory"


def test_demo_seed_is_fictional_and_idempotent() -> None:
    storage = Storage(":memory:")
    assert seed_demo_data(storage) == {"entities_created": 7, "transactions_created": 8}
    assert seed_demo_data(storage) == {"entities_created": 0, "transactions_created": 0}


def test_settings_load_dotenv_without_overriding_process_environment(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("FORGE_API_KEY", raising=False)
    monkeypatch.setenv("FORGE_PORT", "8123")
    (tmp_path / ".env").write_text("FORGE_API_KEY=dotenv-test-key-with-at-least-thirty-two-characters\nFORGE_PORT=9000\n")

    settings = Settings.from_env()

    assert settings.api_key == "dotenv-test-key-with-at-least-thirty-two-characters"
    assert settings.port == 8123


def test_health_returns_service_unavailable_when_database_check_fails(tmp_path) -> None:
    settings = Settings(database_path=":memory:")
    storage = Storage(":memory:")
    storage.check = lambda: False
    client = TestClient(create_app(settings=settings, storage=storage))

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["status"] == "degraded"


def test_settings_reject_short_api_keys_and_unsafe_bind_addresses() -> None:
    with pytest.raises(ValueError, match="at least 32 characters"):
        Settings(api_key="too-short")

    with pytest.raises(ValueError, match="required when binding outside localhost"):
        Settings(host="0.0.0.0")

    with pytest.raises(ValueError, match="example placeholder"):
        Settings(api_key="replace-this-with-a-long-random-secret")

    with pytest.raises(ValueError, match="leading or trailing whitespace"):
        Settings(api_key=" " + "a" * 32)


def test_truncation_is_reported_by_all_analysis_endpoints(tmp_path) -> None:
    database = tmp_path / "bounded.db"
    settings = Settings(database_path=str(database), max_graph_edges=1)
    storage = Storage(str(database))
    client = TestClient(create_app(settings=settings, storage=storage))
    for entity_id in ("A-1", "B-1", "C-1"):
        assert client.post("/api/v1/entities", json=entity_payload(entity_id)).status_code == 201
    assert client.post(
        "/api/v1/transactions", json=transaction_payload("T-1", "A-1", "B-1")
    ).status_code == 201
    assert client.post(
        "/api/v1/transactions", json=transaction_payload("T-2", "B-1", "C-1")
    ).status_code == 201

    assert client.get("/api/v1/analytics/summary").json()["analysis_truncated"] is True
    assert client.get("/api/v1/alerts").json()["analysis_truncated"] is True
    assert client.get("/api/v1/graph").json()["truncated"] is True
    assert client.get("/api/v1/investigations/A-1").json()["analysis_truncated"] is True


def test_settings_validate_limits_for_direct_construction() -> None:
    with pytest.raises(ValueError, match="positive finite number"):
        Settings(high_value_threshold=float("nan"))

    with pytest.raises(ValueError, match="positive integer"):
        Settings(velocity_count=0)

    with pytest.raises(ValueError, match="safety caps"):
        Settings(max_graph_nodes=1001)

    with pytest.raises(ValueError, match="FORGE_PORT"):
        Settings(port=65536)

    with pytest.raises(ValueError, match="surrounding whitespace"):
        Settings(host=" 127.0.0.1 ")


def test_entity_and_transaction_lists_support_stable_offsets(tmp_path) -> None:
    client = make_client(tmp_path)
    for entity_id in ("A-1", "B-1", "C-1"):
        assert client.post("/api/v1/entities", json=entity_payload(entity_id)).status_code == 201
    entity_page = client.get("/api/v1/entities?limit=1&offset=1").json()
    assert [item["entity_id"] for item in entity_page] == ["B-1"]

    for tx_id in ("T-1", "T-2", "T-3"):
        assert client.post(
            "/api/v1/transactions", json=transaction_payload(tx_id, "A-1", "B-1")
        ).status_code == 201
    transaction_page = client.get("/api/v1/transactions?limit=1&offset=1").json()
    assert len(transaction_page) == 1
    assert transaction_page[0]["transaction_id"] == "T-2"


def test_investigation_reports_transaction_result_truncation(tmp_path) -> None:
    client = make_client(tmp_path)
    assert client.post("/api/v1/entities", json=entity_payload("A-1")).status_code == 201
    assert client.post("/api/v1/entities", json=entity_payload("B-1")).status_code == 201
    for tx_id in ("T-1", "T-2", "T-3"):
        assert client.post(
            "/api/v1/transactions", json=transaction_payload(tx_id, "A-1", "B-1")
        ).status_code == 201

    response = client.get("/api/v1/investigations/A-1?transaction_limit=2")
    payload = response.json()

    assert response.status_code == 200
    assert len(payload["transactions"]) == 2
    assert payload["transactions_matched_in_window"] == 3
    assert payload["transactions_returned"] == 2
    assert payload["transactions_truncated"] is True
    assert payload["transaction_window_truncated"] is False


def test_investigation_reports_when_analysis_transaction_window_is_capped(tmp_path) -> None:
    settings = Settings(database_path=str(tmp_path / "capped.db"), max_analysis_transactions=2)
    client = TestClient(create_app(settings=settings, storage=Storage(settings.database_path)))
    for entity_id in ("A-1", "B-1"):
        assert client.post("/api/v1/entities", json=entity_payload(entity_id)).status_code == 201
    for tx_id in ("T-1", "T-2", "T-3"):
        assert client.post(
            "/api/v1/transactions", json=transaction_payload(tx_id, "A-1", "B-1")
        ).status_code == 201

    payload = client.get("/api/v1/investigations/A-1?transaction_limit=10").json()

    assert payload["transactions_matched_in_window"] == 2
    assert payload["transactions_truncated"] is True
    assert payload["transaction_window_truncated"] is True
    assert payload["analysis_truncated"] is True



def test_audit_events_correlate_writes_and_investigation_views_without_payload_data(
    tmp_path,
) -> None:
    client = make_client(tmp_path)
    first_entity = client.post("/api/v1/entities", json=entity_payload("AUDIT-A"))
    second_entity = client.post("/api/v1/entities", json=entity_payload("AUDIT-B"))
    transaction = client.post(
        "/api/v1/transactions",
        json=transaction_payload("AUDIT-TX", "AUDIT-A", "AUDIT-B"),
    )
    investigation = client.get("/api/v1/investigations/AUDIT-A")

    assert first_entity.status_code == 201
    assert second_entity.status_code == 201
    assert transaction.status_code == 201
    assert investigation.status_code == 200
    request_ids = {
        first_entity.headers["X-Request-ID"],
        second_entity.headers["X-Request-ID"],
        transaction.headers["X-Request-ID"],
        investigation.headers["X-Request-ID"],
    }
    assert len(request_ids) == 4
    assert all(len(request_id) == 32 for request_id in request_ids)

    response = client.get("/api/v1/audit-events?limit=20")
    assert response.status_code == 200
    events = response.json()["items"]
    assert len(events) == 4
    recorded = {
        (item["action"], item["object_type"], item["object_id"], item["request_id"])
        for item in events
    }
    assert ("ENTITY_CREATED", "entity", "AUDIT-A", first_entity.headers["X-Request-ID"]) in recorded
    assert ("ENTITY_CREATED", "entity", "AUDIT-B", second_entity.headers["X-Request-ID"]) in recorded
    assert (
        "TRANSACTION_CREATED",
        "transaction",
        "AUDIT-TX",
        transaction.headers["X-Request-ID"],
    ) in recorded
    assert (
        "INVESTIGATION_VIEWED",
        "entity",
        "AUDIT-A",
        investigation.headers["X-Request-ID"],
    ) in recorded
    assert all(
        set(item) == {"event_id", "occurred_at", "request_id", "action", "object_type", "object_id"}
        for item in events
    )
    audit_page = client.get("/api/v1/audit-events?limit=1&offset=1").json()
    assert audit_page["total_events"] == 4
    assert audit_page["returned"] == 1
    assert len(audit_page["items"]) == 1



def test_health_returns_service_unavailable_when_audit_guard_is_missing(tmp_path) -> None:
    settings = Settings(database_path=str(tmp_path / "missing-audit-guard.db"))
    storage = Storage(settings.database_path)
    with storage.connection() as conn:
        conn.execute("DROP TRIGGER trg_audit_events_no_update")
    client = TestClient(create_app(settings=settings, storage=storage))

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["status"] == "degraded"
    assert response.json()["database"] == "unavailable"



def test_analyst_workbench_and_assets_are_served_with_security_headers(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/")

    assert response.status_code == 200
    assert "FORGE" in response.text
    assert "analyst-workbench" in response.text
    assert "Content-Security-Policy" in response.headers
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cache-Control"] == "no-store"

    asset = client.get("/assets/app.js")

    assert asset.status_code == 200
    assert "javascript" in asset.headers["content-type"]
    assert asset.headers["X-Content-Type-Options"] == "nosniff"
    assert "localStorage" not in asset.text
    assert "sessionStorage" not in asset.text
    assert "X-API-Key" in asset.text


def test_api_responses_are_not_cached_and_security_headers_are_set(tmp_path) -> None:
    client = make_client(tmp_path)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_api_key_rejection_includes_request_and_security_headers(tmp_path) -> None:
    client = make_client(
        tmp_path,
        api_key="test-secret-key-with-at-least-thirty-two-characters",
    )

    response = client.get("/api/v1/entities")

    assert response.status_code == 401
    assert response.headers["X-Request-ID"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"
