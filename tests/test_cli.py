from __future__ import annotations

import json
import sys

from forge.cli import main as cli_main
from forge.schemas import EntityCreate
from forge.storage import Storage


def test_cli_backup_verify_and_restore_round_trip(tmp_path, monkeypatch, capsys) -> None:
    database_path = tmp_path / "source.db"
    backup_path = tmp_path / "backups" / "source-backup.sqlite3"
    restored_path = tmp_path / "restored" / "restored.db"
    storage = Storage(str(database_path))
    storage.create_entity(
        EntityCreate(entity_id="CLI-1", name="CLI Backup Entity", entity_type="account")
    )

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FORGE_DATABASE_PATH", str(database_path))
    monkeypatch.delenv("FORGE_API_KEY", raising=False)

    monkeypatch.setattr(
        sys,
        "argv",
        ["forge", "backup", "--destination", str(backup_path)],
    )
    cli_main()
    backup_output = json.loads(capsys.readouterr().out)
    assert backup_output == {"backup": str(backup_path.resolve()), "valid": True}

    monkeypatch.setattr(sys, "argv", ["forge", "verify-backup", str(backup_path)])
    cli_main()
    verify_output = json.loads(capsys.readouterr().out)
    assert verify_output == {"backup": str(backup_path), "valid": True}

    monkeypatch.setattr(
        sys,
        "argv",
        ["forge", "restore", str(backup_path), "--destination", str(restored_path)],
    )
    cli_main()
    restore_output = json.loads(capsys.readouterr().out)
    assert restore_output == {"restored_to": str(restored_path.resolve())}

    restored_storage = Storage(str(restored_path))
    assert restored_storage.get_entity("CLI-1")["name"] == "CLI Backup Entity"
