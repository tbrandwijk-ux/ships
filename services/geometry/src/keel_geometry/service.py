"""Import pipeline: bytes -> OCCT shape -> stats + glTF."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import UTC, datetime

from keel_schema import Shell

from keel_geometry.analysis import analyse, bounding_box
from keel_geometry.shell_io import read_bytes
from keel_geometry.store import ShellStore
from keel_geometry.tessellate import to_glb

log = logging.getLogger("keel.geometry")


def import_shell(data: bytes, filename: str, store: ShellStore) -> Shell:
    t0 = time.perf_counter()
    shape, fmt = read_bytes(data, filename)
    t1 = time.perf_counter()
    stats, issues = analyse(shape)

    shell_id = uuid.uuid4().hex
    store.dir_for(shell_id).mkdir(parents=True, exist_ok=True)
    t2 = time.perf_counter()
    to_glb(shape, store.mesh_path(shell_id))
    t3 = time.perf_counter()

    shell = Shell(
        id=shell_id,
        filename=filename,
        format=fmt,
        imported_at=datetime.now(UTC),
        bbox=bounding_box(shape),
        stats=stats,
        issues=issues,
        mesh_url=f"/api/shells/{shell_id}/mesh.glb",
        import_ms=(t1 - t0) * 1000,
        tessellation_ms=(t3 - t2) * 1000,
    )
    store.save(shell, data)
    log.info(
        "imported %s: %d faces, import %.0f ms, tessellation %.0f ms",
        filename,
        stats.face_count,
        shell.import_ms,
        shell.tessellation_ms,
    )
    return shell
