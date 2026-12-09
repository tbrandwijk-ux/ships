"""Minimal file store for imported shells.

Iteration 0 keeps everything on local disk (one folder per shell). Postgres and object
storage replace this once there are projects and an operation log (iteration 3).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from keel_schema import GeneratorParams, Grid, Operation, RuleReport, Shell, Structure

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

    def grid_path(self, shell_id: str) -> Path:
        return self.dir_for(shell_id) / "grid.json"

    def trimesh_path(self, shell_id: str) -> Path:
        return self.dir_for(shell_id) / "trimesh.npz"

    def source_path(self, shell_id: str) -> Path:
        shell = self.get(shell_id)
        return self.dir_for(shell_id) / f"source.{shell.format.value}"

    def get_grid(self, shell_id: str) -> Grid | None:
        path = self.grid_path(shell_id)
        return Grid.model_validate_json(path.read_text()) if path.exists() else None

    def save_grid(self, shell_id: str, grid: Grid) -> None:
        self.grid_path(shell_id).write_text(grid.model_dump_json(indent=2))

    def operations(self, shell_id: str) -> list[Operation]:
        path = self.dir_for(shell_id) / "operations.jsonl"
        if not path.exists():
            return []
        return [Operation.model_validate_json(line) for line in path.read_text().splitlines()]

    def append_operation(self, shell_id: str, op: Operation) -> None:
        with (self.dir_for(shell_id) / "operations.jsonl").open("a") as fh:
            fh.write(op.model_dump_json() + "\n")

    def get_params(self, shell_id: str) -> GeneratorParams | None:
        path = self.dir_for(shell_id) / "params.json"
        return GeneratorParams.model_validate_json(path.read_text()) if path.exists() else None

    def save_params(self, shell_id: str, params: GeneratorParams) -> None:
        (self.dir_for(shell_id) / "params.json").write_text(params.model_dump_json(indent=2))

    def members_mesh_path(self, shell_id: str) -> Path:
        return self.dir_for(shell_id) / "members.glb"

    def get_structure(self, shell_id: str) -> Structure | None:
        path = self.dir_for(shell_id) / "structure.json"
        return Structure.model_validate_json(path.read_text()) if path.exists() else None

    def save_structure(self, structure: Structure, glb: bytes) -> None:
        self.members_mesh_path(structure.shell_id).write_bytes(glb)
        (self.dir_for(structure.shell_id) / "structure.json").write_text(
            structure.model_dump_json()
        )

    def get_rules(self, shell_id: str) -> RuleReport | None:
        path = self.dir_for(shell_id) / "rules.json"
        return RuleReport.model_validate_json(path.read_text()) if path.exists() else None

    def save_rules(self, report: RuleReport) -> None:
        (self.dir_for(report.shell_id) / "rules.json").write_text(report.model_dump_json())

    def get_history_state(self, shell_id: str) -> tuple[int, set[int]]:
        """(head, discarded seqs). Without a state file every logged operation is active."""
        path = self.dir_for(shell_id) / "state.json"
        if not path.exists():
            return len(self.operations(shell_id)), set()
        data = json.loads(path.read_text())
        return int(data["head"]), set(data.get("discarded", []))

    def save_history_state(self, shell_id: str, head: int, discarded: set[int]) -> None:
        (self.dir_for(shell_id) / "state.json").write_text(
            json.dumps({"head": head, "discarded": sorted(discarded)})
        )
