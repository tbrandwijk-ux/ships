from pathlib import Path

import pytest
from keel_geometry.store import ShellStore

HULLS = Path(__file__).parents[3] / "testdata" / "hulls"


@pytest.fixture
def hulls_dir() -> Path:
    return HULLS


@pytest.fixture
def store(tmp_path: Path) -> ShellStore:
    return ShellStore(tmp_path / "data")
