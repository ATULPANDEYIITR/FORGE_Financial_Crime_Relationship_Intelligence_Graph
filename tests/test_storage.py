from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from forge.schemas import EntityCreate, TransactionCreate
from forge.storage import Storage


def test_analysis_snapshot_returns_bounded_records_and_consistent_counts() -> None:
    storage = Storage(":memory:")
    for entity_id in ("A-1", "B-1", "C-1"):
        storage.create_entity(
            EntityCreate(entity_id=entity_id, name=f"Entity {entity_id}", entity_type="account")
        )

    for transaction_id in ("T-1", "T-2", "T-3"):
        storage.create_transaction(
            TransactionCreate(
                transaction_id=transaction_id,
                from_entity_id="A-1",
                to_entity_id="B-1",
                amount=Decimal("125.00"),
                currency="INR",
                occurred_at=datetime.now(UTC),
                channel="test",
            )
        )

    snapshot = storage.read_analysis_snapshot(
        entity_limit=2,
        transaction_limit=2,
        subject_entity_id="C-1",
    )

    assert snapshot["entity_count"] == 3
    assert snapshot["transaction_count"] == 3
    assert [item["entity_id"] for item in snapshot["entities"]] == ["A-1", "B-1"]
    assert len(snapshot["transactions"]) == 2
    assert snapshot["entities_truncated"] is True
    assert snapshot["transactions_truncated"] is True
    assert snapshot["subject"]["entity_id"] == "C-1"
