"""Import pipeline on the regression hulls. Logs timings for trend tracking."""

import logging
from pathlib import Path

import pytest
from keel_geometry.service import import_shell
from keel_geometry.shell_io import UnsupportedFormatError, detect_format
from keel_geometry.store import ShellStore
from keel_schema import HullFormat

log = logging.getLogger("keel.regression")


@pytest.mark.parametrize("name", ["wigley.step", "wigley.iges"])
def test_import_wigley(name: str, hulls_dir: Path, store: ShellStore) -> None:
    shell = import_shell((hulls_dir / name).read_bytes(), name, store)
    log.info("%s import_ms=%.1f tessellation_ms=%.1f", name, shell.import_ms, shell.tessellation_ms)
    assert shell.format is (HullFormat.STEP if name.endswith("step") else HullFormat.IGES)
    assert shell.bbox.max.x - shell.bbox.min.x == pytest.approx(100_000, rel=1e-3)
    assert shell.bbox.max.y - shell.bbox.min.y == pytest.approx(10_000, rel=1e-3)
    assert shell.stats.face_count == 3
    expected_area_m2 = 2 * 743.95 + 666.67
    assert shell.stats.surface_area_m2 == pytest.approx(expected_area_m2, rel=2e-3)
    mesh = store.mesh_path(shell.id)
    assert mesh.read_bytes()[:4] == b"glTF"
    assert store.get(shell.id) == shell


def test_step_closed_with_volume(hulls_dir: Path, store: ShellStore) -> None:
    shell = import_shell((hulls_dir / "wigley.step").read_bytes(), "wigley.step", store)
    assert shell.stats.closed
    assert shell.stats.volume_m3 == pytest.approx(4 / 9 * 100 * 10 * 6.25, rel=1e-3)
    assert not [i for i in shell.issues if i.severity != "info"]


def test_detect_format() -> None:
    assert detect_format("Hull.STP") is HullFormat.STEP
    assert detect_format("hull.igs") is HullFormat.IGES
    with pytest.raises(UnsupportedFormatError):
        detect_format("hull.3dm")
