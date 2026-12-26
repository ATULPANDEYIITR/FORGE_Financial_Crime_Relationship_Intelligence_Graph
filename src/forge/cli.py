"""Command-line utilities for the FORGE service."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from forge.config import Settings
from forge.csv_import import CSVImportError, load_csv_batch
from forge.schemas import EntityCreate, TransactionCreate
from forge.storage import DuplicateRecordError, Storage


def seed_demo_data(storage: Storage) -> dict[str, int]:
    """Insert a small fictional dataset. Existing identifiers are left unchanged."""
    entities = [
        ("P-100", "Demo Person A", "person", "IN"),
        ("P-200", "Demo Person B", "person", "IN"),
        ("ORG-10", "Demo Trading Co", "organization", "IN"),
        ("ACC-01", "Demo Account 01", "account", "IN"),
        ("ACC-02", "Demo Account 02", "account", "IN"),
        ("ACC-03", "Demo Account 03", "account", "IN"),
        ("MER-01", "Demo Merchant", "merchant", "IN"),
    ]
    created_entities = 0
    for entity_id, name, entity_type, jurisdiction in entities:
        try:
            storage.create_entity(
                EntityCreate(
                    entity_id=entity_id,
                    name=name,
                    entity_type=entity_type,
                    jurisdiction=jurisdiction,
                )
            )
            created_entities += 1
        except DuplicateRecordError:
            pass

    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    samples = [
        ("TX-001", "ACC-01", "ACC-02", "125000", 0),
        ("TX-002", "ACC-02", "ACC-03", "22000", 5),
        ("TX-003", "ACC-03", "ACC-01", "21000", 10),
        ("TX-004", "P-100", "ACC-01", "8000", 15),
        ("TX-005", "P-100", "ACC-02", "7000", 20),
        ("TX-006", "P-100", "ACC-03", "6000", 25),
        ("TX-007", "P-100", "MER-01", "5000", 30),
        ("TX-008", "ORG-10", "MER-01", "9000", 35),
    ]
    created_transactions = 0
    for transaction_id, source, target, amount, minutes in samples:
        try:
            storage.create_transaction(
                TransactionCreate(
                    transaction_id=transaction_id,
                    from_entity_id=source,
                    to_entity_id=target,
                    amount=Decimal(amount),
                    currency="INR",
                    occurred_at=now + timedelta(minutes=minutes),
                    channel="synthetic-demo",
                )
            )
            created_transactions += 1
        except DuplicateRecordError:
            pass
    return {"entities_created": created_entities, "transactions_created": created_transactions}


def main() -> None:
    parser = argparse.ArgumentParser(description="FORGE command-line tools")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-demo", help="insert the fictional demonstration dataset")

    import_parser = commands.add_parser(
        "import-csv", help="validate and atomically import entity and transaction CSV files"
    )
    import_parser.add_argument("--entities", type=Path, help="entity CSV file")
    import_parser.add_argument("--transactions", type=Path, help="transaction CSV file")
    import_parser.add_argument(
        "--dry-run", action="store_true", help="validate database constraints and roll back"
    )

    backup_parser = commands.add_parser("backup", help="create a consistent SQLite backup")
    backup_parser.add_argument("--destination", type=Path)

    verify_parser = commands.add_parser("verify-backup", help="check backup integrity and schema")
    verify_parser.add_argument("backup_path", type=Path)

    restore_parser = commands.add_parser("restore", help="restore a backup to a new database path")
    restore_parser.add_argument("backup_path", type=Path)
    restore_parser.add_argument("--destination", type=Path, required=True)

    args = parser.parse_args()

    if args.command == "import-csv":
        if args.entities is None and args.transactions is None:
            parser.error("import-csv requires --entities, --transactions, or both")
        try:
            batch = load_csv_batch(
                entities_path=args.entities,
                transactions_path=args.transactions,
            )
        except CSVImportError as exc:
            print(
                json.dumps({"status": "invalid", "errors": list(exc.errors)}, indent=2),
                file=sys.stderr,
            )
            raise SystemExit(2) from exc

        settings = Settings.from_env()
        storage = Storage(settings.database_path)
        import_id = uuid.uuid4().hex
        try:
            counts = storage.import_records(
                batch.entities,
                batch.transactions,
                request_id=import_id,
                dry_run=args.dry_run,
            )
        except (DuplicateRecordError, ValueError) as exc:
            print(json.dumps({"status": "rejected", "error": str(exc)}, indent=2), file=sys.stderr)
            raise SystemExit(2) from exc

        print(
            json.dumps(
                {
                    "status": "validated" if args.dry_run else "imported",
                    "import_id": import_id,
                    "dry_run": args.dry_run,
                    **counts,
                },
                indent=2,
            )
        )
        return

    if args.command == "verify-backup":
        valid = Storage.verify_database_file(args.backup_path)
        print(json.dumps({"backup": str(args.backup_path), "valid": valid}, indent=2))
        if not valid:
            raise SystemExit(1)
        return

    if args.command == "restore":
        restored = Storage.restore_from(args.backup_path, args.destination)
        print(json.dumps({"restored_to": str(restored)}, indent=2))
        return

    settings = Settings.from_env()
    storage = Storage(settings.database_path)
    if args.command == "seed-demo":
        print(json.dumps(seed_demo_data(storage), indent=2))
    elif args.command == "backup":
        destination = args.destination or (
            Path("backups")
            / f"forge-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.sqlite3"
        )
        backup = storage.backup_to(destination)
        print(json.dumps({"backup": str(backup), "valid": True}, indent=2))


if __name__ == "__main__":
    main()
