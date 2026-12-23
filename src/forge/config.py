"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True, slots=True)
class Settings:
    database_path: str = "data/forge.db"
    api_key: str | None = None
    high_value_threshold: Decimal = Decimal("100000")
    velocity_count: int = 5
    velocity_window_seconds: int = 3600
    high_degree_threshold: int = 4
    max_analysis_transactions: int = 20_000
    max_graph_nodes: int = 1_000
    max_graph_edges: int = 5_000
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "info"

    def __post_init__(self) -> None:
        if not isinstance(self.database_path, str) or not self.database_path.strip():
            raise ValueError("FORGE_DATABASE_PATH must not be empty")

        try:
            threshold = Decimal(str(self.high_value_threshold))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValueError("FORGE_HIGH_VALUE_THRESHOLD must be a positive finite number") from exc
        if not threshold.is_finite() or threshold <= 0:
            raise ValueError("FORGE_HIGH_VALUE_THRESHOLD must be a positive finite number")
        object.__setattr__(self, "high_value_threshold", threshold)

        positive_fields = {
            "velocity_count": self.velocity_count,
            "velocity_window_seconds": self.velocity_window_seconds,
            "high_degree_threshold": self.high_degree_threshold,
            "max_analysis_transactions": self.max_analysis_transactions,
            "max_graph_nodes": self.max_graph_nodes,
            "max_graph_edges": self.max_graph_edges,
        }
        for field_name, value in positive_fields.items():
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"FORGE {field_name} must be a positive integer")

        if (
            self.max_analysis_transactions > 100_000
            or self.max_graph_nodes > 1_000
            or self.max_graph_edges > 5_000
        ):
            raise ValueError("FORGE analysis limits exceed the supported safety caps")

        if isinstance(self.port, bool) or not isinstance(self.port, int) or not 1 <= self.port <= 65535:
            raise ValueError("FORGE_PORT must be an integer between 1 and 65535")

        if not isinstance(self.host, str) or not self.host or self.host != self.host.strip():
            raise ValueError("FORGE_HOST must be a non-empty hostname without surrounding whitespace")
        object.__setattr__(self, "host", self.host.lower())
        if self.host not in {"127.0.0.1", "localhost", "::1"} and not self.api_key:
            raise ValueError("FORGE_API_KEY is required when binding outside localhost")

        if self.api_key == "":
            object.__setattr__(self, "api_key", None)
        elif self.api_key is not None:
            if not isinstance(self.api_key, str):
                raise ValueError("FORGE_API_KEY must be text")
            if len(self.api_key) < 32:
                raise ValueError("FORGE_API_KEY must contain at least 32 characters")
            if self.api_key != self.api_key.strip():
                raise ValueError("FORGE_API_KEY must not contain leading or trailing whitespace")
            if self.api_key.lower().startswith(("replace-this", "change-me", "your-local-secret")):
                raise ValueError("FORGE_API_KEY must not contain an example placeholder")

        if not isinstance(self.log_level, str):
            raise ValueError("FORGE_LOG_LEVEL must be text")
        normalized_log_level = self.log_level.lower()
        if normalized_log_level not in {"critical", "error", "warning", "info", "debug", "trace"}:
            raise ValueError("FORGE_LOG_LEVEL must be critical, error, warning, info, debug, or trace")
        object.__setattr__(self, "log_level", normalized_log_level)

    @classmethod
    def from_env(cls) -> Settings:
        """Load local .env values without overriding the process environment."""
        load_dotenv(dotenv_path=Path.cwd() / ".env", override=False)
        try:
            threshold = Decimal(os.getenv("FORGE_HIGH_VALUE_THRESHOLD", "100000"))
            velocity_count = int(os.getenv("FORGE_VELOCITY_COUNT", "5"))
            velocity_window = int(os.getenv("FORGE_VELOCITY_WINDOW_SECONDS", "3600"))
            degree_threshold = int(os.getenv("FORGE_HIGH_DEGREE_THRESHOLD", "4"))
            max_transactions = int(os.getenv("FORGE_MAX_ANALYSIS_TRANSACTIONS", "20000"))
            max_nodes = int(os.getenv("FORGE_MAX_GRAPH_NODES", "1000"))
            max_edges = int(os.getenv("FORGE_MAX_GRAPH_EDGES", "5000"))
            port = int(os.getenv("FORGE_PORT", "8000"))
        except (ValueError, InvalidOperation) as exc:
            raise ValueError("FORGE numeric settings must contain valid numbers") from exc

        api_key_value = os.getenv("FORGE_API_KEY")
        api_key = api_key_value if api_key_value else None
        host = os.getenv("FORGE_HOST", "127.0.0.1")
        database_path = os.getenv("FORGE_DATABASE_PATH", "data/forge.db")
        if not database_path.strip():
            raise ValueError("FORGE_DATABASE_PATH must not be empty")
        if database_path != ":memory:":
            database_path = str(Path(database_path).expanduser())

        settings = cls(
            database_path=database_path,
            api_key=api_key,
            high_value_threshold=threshold,
            velocity_count=velocity_count,
            velocity_window_seconds=velocity_window,
            high_degree_threshold=degree_threshold,
            max_analysis_transactions=max_transactions,
            max_graph_nodes=max_nodes,
            max_graph_edges=max_edges,
            host=host,
            port=port,
            log_level=os.getenv("FORGE_LOG_LEVEL", "info"),
        )
        if settings.database_path != ":memory:":
            Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
        return settings
