"""Minimal file store for imported shells.

Iteration 0 keeps everything on local disk (one folder per shell). Postgres and object
storage replace this once there are projects and an operation log (iteration 3).
"""

from __future__ import annotations

import os
from pathlib import Path

from keel_schema import Shell

DEFAULT_DIR = Path(os.environ.get("KEEL_DATA_DIR", ".data"))


class ShellStore:
    def __init__(self, root: Path = DEFAULT_DIR) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def dir_for(self, shell_id: str) -> Path:
        if not shell_id.isalnum():
            raise KeyError(shell_id)
        return self.root / shell_id

    def save(self, shell: Shell, source: bytes) -> None:
        d = self.dir_for(shell.id)
        d.mkdir(parents=True, exist_ok=True)
        (d / f"source.{shell.format.value}").write_bytes(source)
        (d / "shell.json").write_text(shell.model_dump_json(indent=2))

    def get(self, shell_id: str) -> Shell:
        path = self.dir_for(shell_id) / "shell.json"
        if not path.exists():
            raise KeyError(shell_id)
        return Shell.model_validate_json(path.read_text())

    def mesh_path(self, shell_id: str) -> Path:
        return self.dir_for(shell_id) / "mesh.glb"
