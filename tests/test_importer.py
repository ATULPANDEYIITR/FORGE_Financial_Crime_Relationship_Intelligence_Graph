from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from decimal import Decimal

import pytest

import forge.csv_import as csv_import
from forge.cli import main as cli_main
from forge.csv_import import CSVImportError, load_csv_batch
from forge.schemas import EntityCreate, TransactionCreate
from forge.storage import DuplicateRecordError, Storage


def test_csv_batch_validates_entity_and_transaction_rows(tmp_path) -> None:
    entities = tmp_path / "entities.csv"
    transactions = tmp_path / "transactions.csv"
    entities.write_text(
        "entity_id,name,entity_type,jurisdiction\n"
        "CSV-A,Account A,account,IN\n"
        "CSV-B,Account B,account,IN\n",
        encoding="utf-8",
    )
    transactions.write_text(
        "transaction_id,from_entity_id,to_entity_id,amount,currency,occurred_at\n"
        f"CSV-TX,CSV-A,CSV-B,125.50,INR,{datetime.now(UTC).isoformat()}\n",
        encoding="utf-8",
    )

    batch = load_csv_batch(entities_path=entities, transactions_path=transactions)

    assert [item.entity_id for item in batch.entities] == ["CSV-A", "CSV-B"]
    assert batch.transactions[0].transaction_id == "CSV-TX"
    assert batch.transactions[0].channel == "unknown"
    assert batch.transactions[0].status == "posted"


def test_csv_validation_rejects_duplicate_headers_ids_and_unknown_columns(tmp_path) -> None:
    entities = tmp_path / "bad-entities.csv"
    entities.write_text(
        "entity_id,name,name,unexpected\n"
        "DUP-1,First,Second,value\n",
        encoding="utf-8",
    )

    with pytest.raises(CSVImportError) as captured:
        load_csv_batch(entities_path=entities)

    assert any("duplicate column names" in item for item in captured.value.errors)


def test_csv_validation_reports_row_errors_without_echoing_input_values(tmp_path) -> None:
    entities = tmp_path / "invalid-entities.csv"
    entities.write_text(
        "entity_id,name,entity_type\n"
        "bad id,   ,account\n",
        encoding="utf-8",
    )

    with pytest.raises(CSVImportError) as captured:
        load_csv_batch(entities_path=entities)

    message = " ".join(captured.value.errors)
    assert "Entity CSV row 2" in message
    assert "entity_id" in message
    assert "bad id" not in message


def test_storage_csv_import_is_atomic_and_audited() -> None:
    storage = Storage(":memory:")
    storage.create_entity(EntityCreate(entity_id="EXISTING", name="Existing"))
    batch = load_csv_batch_from_text()

    result = storage.import_records(
        batch.entities,
        batch.transactions,
        request_id="importrun123",
    )

    assert result == {"entities_imported": 2, "transactions_imported": 2}
    assert storage.count_entities() == 3
    assert storage.count_transactions() == 2
    audit = storage.list_audit_events(limit=20)
    imported_events = [item for item in audit if item["request_id"] == "importrun123"]
    assert len(imported_events) == 4


def test_storage_csv_dry_run_validates_but_writes_nothing() -> None:
    storage = Storage(":memory:")
    batch = load_csv_batch_from_text()

    result = storage.import_records(
        batch.entities,
        batch.transactions,
        request_id="dryrun123",
        dry_run=True,
    )

    assert result == {"entities_imported": 2, "transactions_imported": 2}
    assert storage.count_entities() == 0
    assert storage.count_transactions() == 0
    assert storage.list_audit_events() == []


def test_storage_csv_import_rejects_missing_references_without_partial_writes() -> None:
    storage = Storage(":memory:")
    batch = load_csv_batch_from_text(missing_reference=True)

    with pytest.raises(ValueError, match="unknown entities") as captured:
        storage.import_records(
            batch.entities,
            batch.transactions,
            request_id="invalidrun123",
        )

    assert "MISSING" not in str(captured.value)
    assert storage.count_entities() == 0
    assert storage.count_transactions() == 0
    assert storage.list_audit_events() == []


def test_import_csv_cli_supports_dry_run_and_commit(tmp_path, monkeypatch, capsys) -> None:
    database = tmp_path / "import-cli.db"
    entities = tmp_path / "entities.csv"
    transactions = tmp_path / "transactions.csv"
    entities.write_text(
        "entity_id,name,entity_type\n"
        "CLI-A,Account A,account\n"
        "CLI-B,Account B,account\n",
        encoding="utf-8",
    )
    transactions.write_text(
        "transaction_id,from_entity_id,to_entity_id,amount,currency,occurred_at\n"
        f"CLI-TX,CLI-A,CLI-B,99.95,INR,{datetime.now(UTC).isoformat()}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("FORGE_DATABASE_PATH", str(database))
    monkeypatch.delenv("FORGE_API_KEY", raising=False)

    command = [
        "forge",
        "import-csv",
        "--entities",
        str(entities),
        "--transactions",
        str(transactions),
    ]
    monkeypatch.setattr(sys, "argv", command + ["--dry-run"])
    cli_main()
    dry_run = json.loads(capsys.readouterr().out)
    assert dry_run["status"] == "validated"
    assert dry_run["entities_imported"] == 2
    assert Storage(str(database)).count_entities() == 0

    monkeypatch.setattr(sys, "argv", command)
    cli_main()
    imported = json.loads(capsys.readouterr().out)
    assert imported["status"] == "imported"
    assert imported["transactions_imported"] == 1
    assert Storage(str(database)).count_entities() == 2
    assert Storage(str(database)).count_transactions() == 1



def test_csv_validation_rejects_duplicate_ids_and_unknown_columns(tmp_path) -> None:
    duplicate_ids = tmp_path / "duplicate-ids.csv"
    duplicate_ids.write_text(
        "entity_id,name\\n"
        "DUP-1,First\\n"
        "DUP-1,Second\\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVImportError, match="duplicate entity_id"):
        load_csv_batch(entities_path=duplicate_ids)

    unknown_column = tmp_path / "unknown-column.csv"
    unknown_column.write_text(
        "entity_id,name,private_note\\n"
        "SAFE-1,Account,not-supported\\n",
        encoding="utf-8",
    )
    with pytest.raises(CSVImportError, match="unsupported columns"):
        load_csv_batch(entities_path=unknown_column)


def test_csv_validation_does_not_ignore_extra_columns_on_blank_rows(tmp_path) -> None:
    entities = tmp_path / "extra-blank-row.csv"
    entities.write_text(
        "entity_id,name\\n"
        ",,unexpected\\n",
        encoding="utf-8",
    )

    with pytest.raises(CSVImportError, match="too many columns"):
        load_csv_batch(entities_path=entities)


def test_csv_validation_enforces_the_row_limit_before_model_parsing(tmp_path, monkeypatch) -> None:
    entities = tmp_path / "over-limit.csv"
    entities.write_text(
        "entity_id,name\\n"
        "ROW-1,First\\n"
        "ROW-2,Second\\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(csv_import, "MAX_CSV_ROWS", 1)

    with pytest.raises(CSVImportError, match="exceeds the 1-row import limit"):
        load_csv_batch(entities_path=entities)


def test_csv_import_rolls_back_staged_entities_when_transaction_conflicts() -> None:
    storage = Storage(":memory:")
    storage.create_entity(EntityCreate(entity_id="OLD-SOURCE", name="Old source"))
    storage.create_entity(EntityCreate(entity_id="OLD-TARGET", name="Old target"))
    storage.create_transaction(
        TransactionCreate(
            transaction_id="BATCH-TX-1",
            from_entity_id="OLD-SOURCE",
            to_entity_id="OLD-TARGET",
            amount=Decimal("1.00"),
            currency="INR",
            occurred_at=datetime.now(UTC),
            channel="test",
        )
    )
    original_audit_count = len(storage.list_audit_events())
    batch = load_csv_batch_from_text()

    with pytest.raises(DuplicateRecordError, match="conflicts with an existing"):
        storage.import_records(
            batch.entities,
            batch.transactions,
            request_id="rollbackrun123",
        )

    assert storage.count_entities() == 2
    assert storage.count_transactions() == 1
    assert storage.get_entity("BATCH-A") is None
    assert storage.get_entity("BATCH-B") is None
    assert len(storage.list_audit_events()) == original_audit_count



def load_csv_batch_from_text(*, missing_reference: bool = False):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    # Keep the helper self-contained and reuse the production CSV parser.
    temporary = TemporaryDirectory()
    root = Path(temporary.name)
    entities = root / "entities.csv"
    transactions = root / "transactions.csv"
    entities.write_text(
        "entity_id,name\n"
        "BATCH-A,Account A\n"
        "BATCH-B,Account B\n",
        encoding="utf-8",
    )
    destination = "MISSING" if missing_reference else "BATCH-B"
    transactions.write_text(
        "transaction_id,from_entity_id,to_entity_id,amount,currency,occurred_at\n"
        f"BATCH-TX-1,BATCH-A,{destination},10.00,INR,{datetime.now(UTC).isoformat()}\n"
        f"BATCH-TX-2,BATCH-B,BATCH-A,20.00,INR,{datetime.now(UTC).isoformat()}\n",
        encoding="utf-8",
    )
    batch = load_csv_batch(entities_path=entities, transactions_path=transactions)
    temporary.cleanup()
    return batch
