"""Command-line utilities for the FORGE service."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from forge.config import Settings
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
    parser.add_argument("command", choices=["seed-demo"])
    args = parser.parse_args()
    settings = Settings.from_env()
    storage = Storage(settings.database_path)
    if args.command == "seed-demo":
        print(json.dumps(seed_demo_data(storage), indent=2))


if __name__ == "__main__":
    main()
