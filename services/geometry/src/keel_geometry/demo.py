"""Demo hull that the web client loads on start, so a fresh visitor sees a model at once.

The hull file comes from ``KEEL_DEMO_HULL``, or from the repository's superyacht test hull when
running from a checkout. It is imported once under a shell id derived from the file's
content, so restarts and deploys reuse it and a changed demo hull is imported anew.

The demo image builds the demo structure while the image is built (``prebuild``) and copies it
into the data volume on start (``seed``), so the demo opens at once even on a small, throttled
machine (ADR 029).
"""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import sys
import threading
from pathlib import Path

from keel_schema import Shell

from keel_geometry.service import ensure_meshes, import_shell, structure, vessel_state
from keel_geometry.store import ShellStore

log = logging.getLogger("keel.demo")

REPO_DEMO_HULL = Path(__file__).parents[4] / "testdata" / "hulls" / "superyacht.step"

_lock = threading.Lock()


def default_demo_hull() -> Path | None:
    configured = os.environ.get("KEEL_DEMO_HULL")
    if configured is not None:
        return Path(configured) if configured else None
    return REPO_DEMO_HULL if REPO_DEMO_HULL.exists() else None


def demo_shell_id(hull: Path) -> str:
    return "demo" + hashlib.sha256(hull.read_bytes()).hexdigest()[:16]


def demo_shell(store: ShellStore, hull: Path) -> Shell:
    """Return the demo shell, importing ``hull`` the first time."""
    shell_id = demo_shell_id(hull)
    with _lock:
        try:
            return store.get(shell_id)
        except KeyError:
            return import_shell(hull.read_bytes(), hull.name, store, shell_id=shell_id)


def prebuild(seed_dir: Path, hull: Path) -> None:
    """Import the demo hull and generate its structure into ``seed_dir`` (image build time)."""
    store = ShellStore(seed_dir)
    shell_id = ensure_meshes(demo_shell(store, hull).id, store).id
    result = structure(shell_id, store)
    log.info("prebuilt demo %s: %d members", shell_id, len(result.members))


def seed(store: ShellStore, seed_dir: Path) -> None:
    """Copy the prebuilt demo into the data store: every file the store does not have yet
    (member geometry above all), and the prebuilt structure when it fits the demo's current
    history while the stored one does not."""
    if not seed_dir.is_dir():
        return
    for src in seed_dir.rglob("*"):
        dst = store.root / src.relative_to(seed_dir)
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        elif not dst.exists():
            shutil.copy2(src, dst)
    for shell_dir in (d for d in seed_dir.iterdir() if d.is_dir()):
        shell_id = shell_dir.name
        seeded = ShellStore(seed_dir).get_structure(shell_id)
        if seeded is None:
            continue
        current = store.get_structure(shell_id)
        key = vessel_state(shell_id, store).key
        if seeded.state_key == key and (current is None or current.state_key != key):
            for name in ("structure.json", "members.glb"):
                shutil.copy2(shell_dir / name, store.dir_for(shell_id) / name)
            log.info("seeded the prebuilt structure of %s", shell_id)


if __name__ == "__main__":
    # python -m keel_geometry.demo SEED_DIR HULL
    logging.basicConfig(level=logging.INFO)
    prebuild(Path(sys.argv[1]), Path(sys.argv[2]))
