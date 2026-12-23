"""Local application entry point."""

from __future__ import annotations

import sys
from pathlib import Path

# Allow running from a source checkout without an editable install.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import uvicorn  # noqa: E402

from forge.config import Settings  # noqa: E402


def main() -> None:
    settings = Settings.from_env()
    if settings.host not in {"127.0.0.1", "localhost", "::1"} and not settings.api_key:
        raise SystemExit("Set FORGE_API_KEY before binding the API to a non-localhost interface.")
    uvicorn.run("forge.api:app", host=settings.host, port=settings.port, log_level=settings.log_level)


if __name__ == "__main__":
    main()
