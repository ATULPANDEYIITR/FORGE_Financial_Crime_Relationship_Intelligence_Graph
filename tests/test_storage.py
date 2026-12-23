from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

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



def test_backup_verify_and_restore_preserve_database_records(tmp_path) -> None:
    source_path = tmp_path / "source.db"
    backup_path = tmp_path / "backups" / "source-backup.sqlite3"
    restored_path = tmp_path / "restored" / "restored.db"
    storage = Storage(str(source_path))
    storage.create_entity(
        EntityCreate(entity_id="BACKUP-1", name="Backup Entity", entity_type="account")
    )

    backup = storage.backup_to(backup_path)

    assert backup == backup_path.resolve()
    assert Storage.verify_database_file(backup) is True
    restored = Storage.restore_from(backup, restored_path)
    assert restored == restored_path.resolve()
    assert Storage.verify_database_file(restored) is True
    restored_storage = Storage(str(restored))
    assert restored_storage.count_entities() == 1
    assert restored_storage.get_entity("BACKUP-1")["name"] == "Backup Entity"


def test_backup_and_restore_never_overwrite_existing_files(tmp_path) -> None:
    storage = Storage(":memory:")
    storage.create_entity(
        EntityCreate(entity_id="SAFE-1", name="Safe Entity", entity_type="account")
    )
    backup_path = tmp_path / "backup.sqlite3"
    backup_path.write_text("keep-existing-file")

    with pytest.raises(FileExistsError):
        storage.backup_to(backup_path)
    assert backup_path.read_text() == "keep-existing-file"

    invalid_backup = tmp_path / "invalid.sqlite3"
    invalid_backup.write_text("not a SQLite database")
    assert Storage.verify_database_file(invalid_backup) is False
    with pytest.raises(ValueError, match="missing, corrupt"):
        Storage.restore_from(invalid_backup, tmp_path / "restored.db")
