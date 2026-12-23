from __future__ import annotations

from pathlib import Path


def test_application_entrypoint_and_package_are_present() -> None:
    root = Path(__file__).resolve().parents[1]
    assert (root / "main.py").is_file()
    assert (root / "pyproject.toml").is_file()
    assert (root / "src" / "forge" / "api.py").is_file()
