"""Small SQLite repository; SQL statements are parameterized and connections are scoped."""

from __future__ import annotations

import os
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from forge.schemas import EntityCreate, TransactionCreate


class DuplicateRecordError(Exception):
    """Raised when an entity or transaction identifier already exists."""


class Storage:
    def __init__(self, database_path: str) -> None:
        self._uri = database_path == ":memory:"
        self.database_path = (
            f"file:forge-{uuid.uuid4().hex}?mode=memory&cache=shared"
            if self._uri
            else str(Path(database_path).expanduser())
        )
        self._keeper = (
            sqlite3.connect(self.database_path, uri=True, check_same_thread=False)
            if self._uri
            else None
        )
        if not self._uri:
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=10, uri=self._uri)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    SCHEMA_VERSION = 1

    def initialize(self) -> None:
        with self.connection() as conn:
            current_version = int(conn.execute("PRAGMA user_version").fetchone()[0])
            if current_version > self.SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {current_version} is newer than "
                    f"the supported version {self.SCHEMA_VERSION}"
                )
            conn.execute("PRAGMA journal_mode = WAL")
            schema_script = f"""
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS entities (
                entity_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                entity_type TEXT NOT NULL,
                jurisdiction TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                from_entity_id TEXT NOT NULL REFERENCES entities(entity_id),
                to_entity_id TEXT NOT NULL REFERENCES entities(entity_id),
                amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                occurred_at TEXT NOT NULL,
                channel TEXT NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                occurred_at TEXT NOT NULL,
                request_id TEXT NOT NULL,
                action TEXT NOT NULL CHECK (
                    action IN ('ENTITY_CREATED', 'TRANSACTION_CREATED', 'INVESTIGATION_VIEWED')
                ),
                object_type TEXT NOT NULL CHECK (object_type IN ('entity', 'transaction')),
                object_id TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_audit_events_time
                ON audit_events(occurred_at DESC, event_id DESC);
            CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_update
            BEFORE UPDATE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'audit events are append-only');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_delete
            BEFORE DELETE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'audit events are append-only');
            END;
            CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_replace
            BEFORE INSERT ON audit_events
            WHEN EXISTS (SELECT 1 FROM audit_events WHERE event_id = NEW.event_id)
            BEGIN
                SELECT RAISE(ABORT, 'audit events are append-only');
            END;
            CREATE INDEX IF NOT EXISTS idx_transactions_from_time
                ON transactions(from_entity_id, occurred_at);
            CREATE INDEX IF NOT EXISTS idx_transactions_to_time
                ON transactions(to_entity_id, occurred_at);
            CREATE INDEX IF NOT EXISTS idx_transactions_time
                ON transactions(occurred_at);
            PRAGMA user_version = {self.SCHEMA_VERSION};
            COMMIT;
            """
            try:
                conn.executescript(schema_script)
            except Exception:
                if conn.in_transaction:
                    conn.rollback()
                raise

    @staticmethod
    def _entity(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "entity_id": row["entity_id"],
            "name": row["name"],
            "entity_type": row["entity_type"],
            "jurisdiction": row["jurisdiction"],
            "created_at": row["created_at"],
        }

    @staticmethod
    def _transaction(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "transaction_id": row["transaction_id"],
            "from_entity_id": row["from_entity_id"],
            "to_entity_id": row["to_entity_id"],
            "amount": Decimal(row["amount"]),
            "currency": row["currency"],
            "occurred_at": row["occurred_at"],
            "channel": row["channel"],
            "status": row["status"],
        }

    @staticmethod
    def _is_unique_constraint_error(exc: sqlite3.IntegrityError) -> bool:
        """Identify primary-key/unique conflicts without hiding other integrity failures."""
        error_code = getattr(exc, "sqlite_errorcode", None)
        unique_codes = {
            getattr(sqlite3, "SQLITE_CONSTRAINT_PRIMARYKEY", -1),
            getattr(sqlite3, "SQLITE_CONSTRAINT_UNIQUE", -2),
        }
        if error_code in unique_codes:
            return True
        return "UNIQUE constraint failed:" in str(exc)

    def create_entity(
        self, item: EntityCreate, request_id: str | None = None
    ) -> dict[str, Any]:
        created_at = datetime.now(UTC).isoformat()
        try:
            with self.connection() as conn:
                conn.execute(
                    "INSERT INTO entities(entity_id, name, entity_type, jurisdiction, created_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (item.entity_id, item.name, item.entity_type, item.jurisdiction, created_at),
                )
                self._insert_audit_event(
                    conn, "ENTITY_CREATED", "entity", item.entity_id, request_id, created_at
                )
        except sqlite3.IntegrityError as exc:
            if self._is_unique_constraint_error(exc):
                raise DuplicateRecordError(item.entity_id) from exc
            raise
        return self.get_entity(item.entity_id)  # type: ignore[return-value]

    def get_entity(self, entity_id: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM entities WHERE entity_id = ?", (entity_id,)).fetchone()
        return self._entity(row) if row else None

    def list_entities(self, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM entities ORDER BY entity_id LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
        return [self._entity(row) for row in rows]

    def count_entities(self) -> int:
        with self.connection() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0])

    def create_transaction(
        self, item: TransactionCreate, request_id: str | None = None
    ) -> dict[str, Any]:
        timestamp = item.occurred_at.astimezone(UTC).isoformat()
        ingested_at = datetime.now(UTC).isoformat()
        try:
            with self.connection() as conn:
                conn.execute(
                    "INSERT INTO transactions(transaction_id, from_entity_id, to_entity_id, "
                    "amount, currency, occurred_at, channel, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        item.transaction_id,
                        item.from_entity_id,
                        item.to_entity_id,
                        format(item.amount, "f"),
                        item.currency,
                        timestamp,
                        item.channel,
                        item.status,
                    ),
                )
                self._insert_audit_event(
                    conn,
                    "TRANSACTION_CREATED",
                    "transaction",
                    item.transaction_id,
                    request_id,
                    ingested_at,
                )
        except sqlite3.IntegrityError as exc:
            if self._is_unique_constraint_error(exc):
                raise DuplicateRecordError(item.transaction_id) from exc
            raise
        return self.get_transaction(item.transaction_id)  # type: ignore[return-value]

    def get_transaction(self, transaction_id: str) -> dict[str, Any] | None:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM transactions WHERE transaction_id = ?", (transaction_id,)
            ).fetchone()
        return self._transaction(row) if row else None

    def list_transactions(self, limit: int = 20_000, offset: int = 0) -> list[dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM transactions ORDER BY occurred_at DESC, transaction_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [self._transaction(row) for row in rows]

    def count_transactions(self) -> int:
        with self.connection() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0])

    @staticmethod
    def _insert_audit_event(
        conn: sqlite3.Connection,
        action: str,
        object_type: str,
        object_id: str,
        request_id: str | None,
        occurred_at: str | None = None,
    ) -> None:
        correlation_id = request_id or uuid.uuid4().hex
        if not correlation_id.isalnum() or len(correlation_id) > 64:
            raise ValueError("request_id must contain 1-64 alphanumeric characters")
        conn.execute(
            "INSERT INTO audit_events(occurred_at, request_id, action, object_type, object_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (occurred_at or datetime.now(UTC).isoformat(), correlation_id, action, object_type, object_id),
        )

    def record_investigation_view(self, entity_id: str, request_id: str) -> None:
        with self.connection() as conn:
            self._insert_audit_event(
                conn, "INVESTIGATION_VIEWED", "entity", entity_id, request_id
            )

    def read_audit_events(self, limit: int = 200, offset: int = 0) -> dict[str, Any]:
        """Read one audit page and its total count from the same SQLite snapshot."""
        with self.connection() as conn:
            conn.execute("BEGIN")
            total_events = int(conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0])
            rows = conn.execute(
                "SELECT event_id, occurred_at, request_id, action, object_type, object_id "
                "FROM audit_events ORDER BY occurred_at DESC, event_id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return {"total_events": total_events, "items": [dict(row) for row in rows]}

    def list_audit_events(self, limit: int = 200, offset: int = 0) -> list[dict[str, Any]]:
        """Return only the requested audit page for repository callers."""
        return self.read_audit_events(limit=limit, offset=offset)["items"]

    def read_analysis_snapshot(
        self,
        *,
        entity_limit: int,
        transaction_limit: int,
        subject_entity_id: str | None = None,
    ) -> dict[str, Any]:
        """Read bounded analysis records and their counts from one SQLite snapshot."""
        with self.connection() as conn:
            # BEGIN before the first SELECT pins all subsequent reads to one SQLite
            # snapshot, even when another connection commits writes concurrently.
            conn.execute("BEGIN")
            entity_count = int(conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0])
            transaction_count = int(
                conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            )
            entity_rows = conn.execute(
                "SELECT * FROM entities ORDER BY entity_id LIMIT ?", (entity_limit,)
            ).fetchall()
            transaction_rows = conn.execute(
                "SELECT * FROM transactions "
                "ORDER BY occurred_at DESC, transaction_id DESC LIMIT ?",
                (transaction_limit,),
            ).fetchall()
            subject_row = None
            if subject_entity_id is not None:
                subject_row = conn.execute(
                    "SELECT * FROM entities WHERE entity_id = ?", (subject_entity_id,)
                ).fetchone()

        return {
            "entities": [self._entity(row) for row in entity_rows],
            "transactions": [self._transaction(row) for row in transaction_rows],
            "entity_count": entity_count,
            "transaction_count": transaction_count,
            "entities_truncated": entity_count > entity_limit,
            "transactions_truncated": transaction_count > transaction_limit,
            "subject": self._entity(subject_row) if subject_row else None,
        }

    def backup_to(self, destination: str | Path) -> Path:
        """Create a consistent, verified SQLite backup without overwriting a file."""
        return self._copy_database(self.database_path, self._uri, destination)

    @staticmethod
    def verify_database_file(database_path: str | Path) -> bool:
        """Return whether a database file passes integrity and required-schema checks."""
        path = Path(database_path).expanduser()
        if not path.is_file():
            return False
        try:
            uri = path.resolve().as_uri() + "?mode=ro"
            with sqlite3.connect(uri, timeout=10, uri=True) as conn:
                return Storage._is_valid_database(conn)
        except sqlite3.Error:
            return False

    @staticmethod
    def restore_from(backup_path: str | Path, destination: str | Path) -> Path:
        """Restore a verified backup to a new database path without replacing a file."""
        source = Path(backup_path).expanduser()
        if not Storage.verify_database_file(source):
            raise ValueError("Backup is missing, corrupt, or does not contain the FORGE schema")
        return Storage._copy_database(source.resolve().as_uri() + "?mode=ro", True, destination)

    @staticmethod
    def _has_required_schema(conn: sqlite3.Connection) -> bool:
        schema_version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if schema_version != Storage.SCHEMA_VERSION:
            return False
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        triggers = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'trigger'"
            ).fetchall()
        }
        required_tables = {"entities", "transactions", "audit_events"}
        required_triggers = {
            "trg_audit_events_no_update",
            "trg_audit_events_no_delete",
            "trg_audit_events_no_replace",
        }
        return required_tables.issubset(tables) and required_triggers.issubset(triggers)

    @staticmethod
    def _has_valid_foreign_keys(conn: sqlite3.Connection) -> bool:
        return conn.execute("PRAGMA foreign_key_check").fetchone() is None

    @staticmethod
    def _is_valid_database(conn: sqlite3.Connection) -> bool:
        integrity = conn.execute("PRAGMA integrity_check").fetchall()
        return (
            integrity == [("ok",)]
            and Storage._has_required_schema(conn)
            and Storage._has_valid_foreign_keys(conn)
        )

    @staticmethod
    def _copy_database(
        source_database: str,
        source_uri: bool,
        destination: str | Path,
    ) -> Path:
        target = Path(destination).expanduser()
        if target.exists():
            raise FileExistsError(f"Destination already exists: {target}")
        if not source_uri and Path(source_database).expanduser().resolve() == target.resolve():
            raise ValueError("Source and destination database paths must be different")

        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        source = sqlite3.connect(source_database, timeout=10, uri=source_uri)
        target_connection: sqlite3.Connection | None = None
        try:
            target_connection = sqlite3.connect(temporary, timeout=10)
            source.backup(target_connection)
            target_connection.commit()
            if not Storage._is_valid_database(target_connection):
                raise sqlite3.DatabaseError("Database copy failed integrity or schema checks")
            target_connection.close()
            target_connection = None
            source.close()

            # Backups contain sensitive financial records. On POSIX, remove group and
            # other access before publishing the completed file.
            if os.name == "posix":
                os.chmod(temporary, 0o600)

            # A same-directory hard link publishes the completed file atomically and
            # fails rather than overwriting a destination created by another process.
            os.link(temporary, target)
            return target.resolve()
        finally:
            if target_connection is not None:
                target_connection.close()
            source.close()
            temporary.unlink(missing_ok=True)

    def check(self) -> bool:
        with self.connection() as conn:
            integrity = conn.execute("PRAGMA quick_check").fetchone()[0]
            return (
                integrity == "ok"
                and self._has_required_schema(conn)
                and self._has_valid_foreign_keys(conn)
            )

    def import_records(
        self,
        entities: list[EntityCreate],
        transactions: list[TransactionCreate],
        *,
        request_id: str,
        dry_run: bool = False,
    ) -> dict[str, int]:
        """Insert a validated CSV batch atomically and correlate its audit events.

        A dry run executes the same database constraints and insert paths, then
        rolls the transaction back so it leaves no records or audit events.
        """
        entity_ids = [item.entity_id for item in entities]
        transaction_ids = [item.transaction_id for item in transactions]
        if len(entity_ids) != len(set(entity_ids)):
            raise ValueError("CSV import contains duplicate entity_id values")
        if len(transaction_ids) != len(set(transaction_ids)):
            raise ValueError("CSV import contains duplicate transaction_id values")

        staged_entity_ids = set(entity_ids)
        referenced_entity_ids = {
            entity_id
            for item in transactions
            for entity_id in (item.from_entity_id, item.to_entity_id)
        }

        try:
            with self.connection() as conn:
                # Reserve the writer lock before validating references so another
                # writer cannot invalidate the pre-flight checks before inserts.
                conn.execute("BEGIN IMMEDIATE")

                missing_entity_ids = sorted(
                    entity_id
                    for entity_id in referenced_entity_ids - staged_entity_ids
                    if conn.execute(
                        "SELECT 1 FROM entities WHERE entity_id = ?", (entity_id,)
                    ).fetchone()
                    is None
                )
                if missing_entity_ids:
                    raise ValueError(
                        "Transactions reference unknown entities: "
                        + ", ".join(missing_entity_ids[:20])
                    )

                for item in entities:
                    created_at = datetime.now(UTC).isoformat()
                    conn.execute(
                        "INSERT INTO entities(entity_id, name, entity_type, jurisdiction, created_at) "
                        "VALUES (?, ?, ?, ?, ?)",
                        (item.entity_id, item.name, item.entity_type, item.jurisdiction, created_at),
                    )
                    self._insert_audit_event(
                        conn, "ENTITY_CREATED", "entity", item.entity_id, request_id, created_at
                    )

                for item in transactions:
                    occurred_at = item.occurred_at.astimezone(UTC).isoformat()
                    ingested_at = datetime.now(UTC).isoformat()
                    conn.execute(
                        "INSERT INTO transactions(transaction_id, from_entity_id, to_entity_id, "
                        "amount, currency, occurred_at, channel, status) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            item.transaction_id,
                            item.from_entity_id,
                            item.to_entity_id,
                            format(item.amount, "f"),
                            item.currency,
                            occurred_at,
                            item.channel,
                            item.status,
                        ),
                    )
                    self._insert_audit_event(
                        conn,
                        "TRANSACTION_CREATED",
                        "transaction",
                        item.transaction_id,
                        request_id,
                        ingested_at,
                    )

                if dry_run:
                    conn.rollback()
        except sqlite3.IntegrityError as exc:
            if self._is_unique_constraint_error(exc):
                raise DuplicateRecordError(
                    "CSV import conflicts with an existing entity or transaction identifier"
                ) from exc
            raise

        return {
            "entities_imported": len(entities),
            "transactions_imported": len(transactions),
        }
