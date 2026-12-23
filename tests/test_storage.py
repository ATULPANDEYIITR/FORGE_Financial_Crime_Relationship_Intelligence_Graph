from __future__ import annotations

import os
import sqlite3
import stat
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
    if os.name == "posix":
        assert stat.S_IMODE(backup.stat().st_mode) == 0o600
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



def test_audit_events_are_append_only() -> None:
    storage = Storage(":memory:")
    storage.create_entity(
        EntityCreate(entity_id="AUDIT-1", name="Audit Entity", entity_type="account"),
        request_id="request123",
    )

    events = storage.list_audit_events()

    assert len(events) == 1
    assert events[0]["action"] == "ENTITY_CREATED"
    assert events[0]["request_id"] == "request123"
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with storage.connection() as conn:
            conn.execute(
                "UPDATE audit_events SET object_id = ? WHERE event_id = ?",
                ("CHANGED", events[0]["event_id"]),
            )
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with storage.connection() as conn:
            conn.execute("DELETE FROM audit_events WHERE event_id = ?", (events[0]["event_id"],))
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with storage.connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO audit_events "
                "(event_id, occurred_at, request_id, action, object_type, object_id) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    events[0]["event_id"],
                    events[0]["occurred_at"],
                    events[0]["request_id"],
                    events[0]["action"],
                    events[0]["object_type"],
                    "REPLACED",
                ),
            )
    assert storage.list_audit_events()[0]["object_id"] == "AUDIT-1"



@pytest.mark.parametrize(
    "trigger_name",
    [
        "trg_audit_events_no_update",
        "trg_audit_events_no_delete",
        "trg_audit_events_no_replace",
    ],
)
def test_backup_verification_requires_audit_protection_triggers(tmp_path, trigger_name) -> None:
    database_path = tmp_path / f"without-{trigger_name}.db"
    storage = Storage(str(database_path))

    with storage.connection() as conn:
        conn.execute(f"DROP TRIGGER {trigger_name}")

    assert Storage.verify_database_file(database_path) is False



def test_schema_version_migrates_legacy_database_and_preserves_records(tmp_path) -> None:
    database_path = tmp_path / "legacy.db"
    with sqlite3.connect(database_path) as conn:
        conn.executescript(
            """
            CREATE TABLE entities (
                entity_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                jurisdiction TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE transactions (
                transaction_id TEXT PRIMARY KEY,
                from_entity_id TEXT NOT NULL REFERENCES entities(entity_id),
                to_entity_id TEXT NOT NULL REFERENCES entities(entity_id),
                amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                channel TEXT NOT NULL,
                status TEXT NOT NULL
            );
            INSERT INTO entities VALUES (
                'LEGACY-1', 'Legacy Entity', 'account', 'IN', '2026-01-01T00:00:00+00:00'
            );
            """
        )
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 0

    storage = Storage(str(database_path))

    with storage.connection() as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == Storage.SCHEMA_VERSION
        audit_table = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='audit_events'"
        ).fetchone()
        assert audit_table is not None
    assert storage.get_entity("LEGACY-1")["name"] == "Legacy Entity"
    assert Storage.verify_database_file(database_path) is True


def test_database_with_newer_schema_version_is_rejected(tmp_path) -> None:
    database_path = tmp_path / "future.db"
    Storage(str(database_path))
    with sqlite3.connect(database_path) as conn:
        conn.execute("PRAGMA user_version = 99")

    with pytest.raises(RuntimeError, match="newer than the supported version"):
        Storage(str(database_path))



def test_storage_health_check_requires_supported_schema_and_audit_guards(tmp_path) -> None:
    database_path = tmp_path / "health.db"
    storage = Storage(str(database_path))
    assert storage.check() is True

    with storage.connection() as conn:
        conn.execute("DROP TRIGGER trg_audit_events_no_delete")

    assert storage.check() is False



def test_health_and_backup_verification_reject_foreign_key_violations(tmp_path) -> None:
    database_path = tmp_path / "broken-relations.db"
    storage = Storage(str(database_path))

    with sqlite3.connect(database_path) as conn:
        conn.execute(
            "INSERT INTO transactions(transaction_id, from_entity_id, to_entity_id, "
            "amount, currency, occurred_at, channel, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "ORPHAN-TX",
                "MISSING-SOURCE",
                "MISSING-DESTINATION",
                "12.00",
                "INR",
                "2026-01-01T00:00:00+00:00",
                "test",
                "posted",
            ),
        )

    assert storage.check() is False
    assert Storage.verify_database_file(database_path) is False



def test_entity_creation_preserves_audit_integrity_errors_and_rolls_back(
    tmp_path, monkeypatch
) -> None:
    storage = Storage(str(tmp_path / "entity-audit-failure.db"))

    def fail_audit(*args, **kwargs) -> None:
        raise sqlite3.IntegrityError("audit insert rejected")

    monkeypatch.setattr(storage, "_insert_audit_event", fail_audit)

    with pytest.raises(sqlite3.IntegrityError, match="audit insert rejected"):
        storage.create_entity(
            EntityCreate(entity_id="ROLLBACK-ENTITY", name="Rollback Entity", entity_type="account")
        )

    assert storage.get_entity("ROLLBACK-ENTITY") is None
    assert storage.list_audit_events() == []


def test_transaction_creation_preserves_audit_integrity_errors_and_rolls_back(
    tmp_path, monkeypatch
) -> None:
    storage = Storage(str(tmp_path / "transaction-audit-failure.db"))
    storage.create_entity(
        EntityCreate(entity_id="ROLLBACK-SOURCE", name="Source", entity_type="account")
    )
    storage.create_entity(
        EntityCreate(entity_id="ROLLBACK-DEST", name="Destination", entity_type="account")
    )
    original_audit_count = len(storage.list_audit_events())

    def fail_audit(*args, **kwargs) -> None:
        raise sqlite3.IntegrityError("audit insert rejected")

    monkeypatch.setattr(storage, "_insert_audit_event", fail_audit)

    with pytest.raises(sqlite3.IntegrityError, match="audit insert rejected"):
        storage.create_transaction(
            TransactionCreate(
                transaction_id="ROLLBACK-TX",
                from_entity_id="ROLLBACK-SOURCE",
                to_entity_id="ROLLBACK-DEST",
                amount=Decimal("50.00"),
                currency="INR",
                occurred_at=datetime.now(UTC),
                channel="test",
            )
        )

    assert storage.get_transaction("ROLLBACK-TX") is None
    assert len(storage.list_audit_events()) == original_audit_count



def test_restored_database_uses_restrictive_permissions_on_posix(tmp_path) -> None:
    if os.name != "posix":
        pytest.skip("POSIX file mode assertions are not applicable on Windows")
    source = Storage(str(tmp_path / "source-permissions.db"))
    backup = source.backup_to(tmp_path / "source-permissions-backup.db")
    restored = Storage.restore_from(backup, tmp_path / "restored-permissions.db")

    assert stat.S_IMODE(restored.stat().st_mode) == 0o600
