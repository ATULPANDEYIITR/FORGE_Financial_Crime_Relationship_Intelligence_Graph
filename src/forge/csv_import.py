"""Validated CSV import for entity and transaction datasets.

CSV input stays on the operator's machine. Values are validated through the same
Pydantic schemas used by the API before any database writes are attempted.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from forge.schemas import EntityCreate, TransactionCreate

MAX_CSV_ROWS = 50_000
ModelT = TypeVar("ModelT", bound=BaseModel)


class CSVImportError(ValueError):
    """Raised when one or more CSV files fail structural or row validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = tuple(errors)
        super().__init__("; ".join(errors))


@dataclass(frozen=True, slots=True)
class CSVImportBatch:
    """Validated records ready for one atomic storage operation."""

    entities: list[EntityCreate]
    transactions: list[TransactionCreate]


def _read_csv(
    path: Path,
    *,
    record_name: str,
    model: type[ModelT],
    required_fields: set[str],
    optional_fields: set[str],
    identifier_field: str,
) -> list[ModelT]:
    allowed_fields = required_fields | optional_fields
    errors: list[str] = []
    records: list[ModelT] = []
    seen_ids: set[str] = set()

    try:
        with path.open("r", encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source, restkey="__extra_fields__")
            headers = reader.fieldnames
            if not headers:
                raise CSVImportError([f"{record_name} CSV has no header row"])
            if len(headers) != len(set(headers)):
                raise CSVImportError([f"{record_name} CSV contains duplicate column names"])

            missing = sorted(required_fields - set(headers))
            unknown = sorted(set(headers) - allowed_fields)
            if missing:
                errors.append(f"{record_name} CSV is missing required columns: {', '.join(missing)}")
            if unknown:
                errors.append(f"{record_name} CSV has unsupported columns: {', '.join(unknown)}")
            if errors:
                raise CSVImportError(errors)

            rows_seen = 0
            for row_number, row in enumerate(reader, start=2):
                if row.get("__extra_fields__"):
                    errors.append(f"{record_name} CSV row {row_number}: too many columns")
                    continue

                values = {key: value for key, value in row.items() if key != "__extra_fields__"}
                if not any(value is not None and str(value).strip() for value in values.values()):
                    continue

                rows_seen += 1
                if rows_seen > MAX_CSV_ROWS:
                    errors.append(
                        f"{record_name} CSV exceeds the {MAX_CSV_ROWS:,}-row import limit"
                    )
                    break

                payload = {key: value for key, value in values.items() if value is not None}
                for optional_field in optional_fields:
                    if payload.get(optional_field) == "":
                        payload.pop(optional_field)

                try:
                    record = model.model_validate(payload)
                except ValidationError as exc:
                    details = [
                        f"{'.'.join(str(part) for part in issue['loc'])}: {issue['msg']}"
                        for issue in exc.errors(include_url=False)
                    ]
                    errors.append(
                        f"{record_name} CSV row {row_number}: " + "; ".join(details)
                    )
                    continue

                identifier = str(getattr(record, identifier_field))
                if identifier in seen_ids:
                    errors.append(
                        f"{record_name} CSV row {row_number}: duplicate {identifier_field} in file"
                    )
                    continue
                seen_ids.add(identifier)
                records.append(record)

    except CSVImportError:
        raise
    except (OSError, UnicodeError, csv.Error) as exc:
        raise CSVImportError([f"Could not read {record_name} CSV '{path.name}': {exc}"]) from exc

    if not records and not errors:
        errors.append(f"{record_name} CSV contains no data rows")
    if errors:
        raise CSVImportError(errors)
    return records


def load_csv_batch(
    *,
    entities_path: Path | None = None,
    transactions_path: Path | None = None,
) -> CSVImportBatch:
    """Read and validate supplied CSV files without modifying the database."""
    if entities_path is None and transactions_path is None:
        raise CSVImportError(["Provide at least one of --entities or --transactions"])

    errors: list[str] = []
    entities: list[EntityCreate] = []
    transactions: list[TransactionCreate] = []

    if entities_path is not None:
        try:
            entities = _read_csv(
                entities_path,
                record_name="Entity",
                model=EntityCreate,
                required_fields={"entity_id", "name"},
                optional_fields={"entity_type", "jurisdiction"},
                identifier_field="entity_id",
            )
        except CSVImportError as exc:
            errors.extend(exc.errors)

    if transactions_path is not None:
        try:
            transactions = _read_csv(
                transactions_path,
                record_name="Transaction",
                model=TransactionCreate,
                required_fields={
                    "transaction_id",
                    "from_entity_id",
                    "to_entity_id",
                    "amount",
                    "currency",
                    "occurred_at",
                },
                optional_fields={"channel", "status"},
                identifier_field="transaction_id",
            )
        except CSVImportError as exc:
            errors.extend(exc.errors)

    if errors:
        raise CSVImportError(errors)
    return CSVImportBatch(entities=entities, transactions=transactions)
