"""Demo hull that the web client loads on start, so a fresh visitor sees a model at once.

The hull file comes from ``KEEL_DEMO_HULL``, or from the repository's superyacht test hull when
running from a checkout. It is imported once; the shell id is kept in the store under a name
derived from the file's content, so restarts reuse it and a changed demo hull is imported anew.
"""

from __future__ import annotations

import hashlib
import os
import threading
from pathlib import Path

from keel_schema import Shell

from keel_geometry.service import import_shell
from keel_geometry.store import ShellStore

REPO_DEMO_HULL = Path(__file__).parents[4] / "testdata" / "hulls" / "superyacht.step"
POINTER = "demo-shell-{digest}.txt"

_lock = threading.Lock()


def default_demo_hull() -> Path | None:
    configured = os.environ.get("KEEL_DEMO_HULL")
    if configured is not None:
        return Path(configured) if configured else None
    return REPO_DEMO_HULL if REPO_DEMO_HULL.exists() else None


def demo_shell(store: ShellStore, hull: Path) -> Shell:
    """Return the demo shell, importing ``hull`` the first time."""
    data = hull.read_bytes()
    pointer = store.root / POINTER.format(digest=hashlib.sha256(data).hexdigest()[:16])
    with _lock:
        if pointer.exists():
            try:
                return store.get(pointer.read_text().strip())
            except KeyError:
                pass
        shell = import_shell(data, hull.name, store)
        pointer.write_text(shell.id)
        return shell
