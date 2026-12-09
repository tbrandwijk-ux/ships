"""Grid sections on the Wigley hull against analytic values. Logs regeneration time."""

import logging
import math
from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, grid_view, import_shell
from keel_geometry.slicing import polyline_length
from keel_geometry.store import ShellStore
from keel_geometry.testhulls.wigley import DEFAULT_B, DEFAULT_L, DEFAULT_T, half_breadth
from keel_schema import GridLineKind, SetFrameSpacing, ShellPartKind

log = logging.getLogger("keel.regression")
L, B, T = DEFAULT_L, DEFAULT_B, DEFAULT_T


def _girth_at(x: float) -> float:
    """Section contour length at x: both sides plus the deck line (analytic, numeric)."""
    n = 20_000
    s = 0.0
    for i in range(n):
        z0, z1 = T * i / n, T * (i + 1) / n
        y0, y1 = half_breadth(x, z0, L, B, T), half_breadth(x, z1, L, B, T)
        s += math.hypot(z1 - z0, y1 - y0)
    return 2 * s + 2 * half_breadth(x, T, L, B, T)


def _waterline_length(z: float) -> float:
    n = 20_000
    s = 0.0
    for i in range(n):
        x0, x1 = L * i / n, L * (i + 1) / n
        y0, y1 = half_breadth(x0, z, L, B, T), half_breadth(x1, z, L, B, T)
        s += math.hypot(x1 - x0, y1 - y0)
    return 2 * s


@pytest.fixture
def wigley_id(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "wigley.step").read_bytes(), "wigley.step", store).id


def test_parts_hull_and_deck(hulls_dir: Path, store: ShellStore) -> None:
    shell = import_shell((hulls_dir / "wigley.step").read_bytes(), "wigley.step", store)
    parts = {p.kind: p for p in shell.parts}
    assert parts[ShellPartKind.HULL].face_count == 2
    assert parts[ShellPartKind.DECK].face_count == 1
    assert parts[ShellPartKind.DECK].area_m2 == pytest.approx(2 / 3 * 100 * 10, rel=1e-3)


def test_default_grid_sections(wigley_id: str, store: ShellStore) -> None:
    view = grid_view(wigley_id, store)
    log.info("wigley grid: %d lines in %.0f ms", len(view.lines), view.compute_ms)
    frames = [ln for ln in view.lines if ln.kind is GridLineKind.FRAME]
    # Frames 1..153 cut the hull; 0 and 154 are at/after the ends.
    assert [ln.label for ln in frames] == [f"Fr {n}" for n in range(1, 154)]
    assert {ln.label for ln in frames if ln.zone_boundary} == {"Fr 31", "Fr 123"}
    assert view.compute_ms < 2000

    for ln in frames[::25]:
        x = ln.position_mm
        measured = sum(polyline_length(p) for p in ln.polylines)
        assert measured == pytest.approx(_girth_at(x), rel=5e-3), ln.label

    waterlines = [ln for ln in view.lines if ln.kind is GridLineKind.WATERLINE]
    assert [ln.position_mm for ln in waterlines] == [1300, 2600, 3900, 5200]
    for ln in waterlines:
        measured = sum(polyline_length(p) for p in ln.polylines)
        assert measured == pytest.approx(_waterline_length(ln.position_mm), rel=5e-3)

    buttocks = [ln for ln in view.lines if ln.kind is GridLineKind.BUTTOCK]
    assert [ln.label for ln in buttocks] == [
        "y -3900",
        "y -2600",
        "y -1300",
        "CL",
        "y 1300",
        "y 2600",
        "y 3900",
    ]


def test_midship_section_is_one_closed_loop(wigley_id: str, store: ShellStore) -> None:
    view = grid_view(wigley_id, store)
    mid = next(ln for ln in view.lines if ln.label == "Fr 77")
    pts = [
        p for poly in mid.polylines for p in zip(poly[0::3], poly[1::3], poly[2::3], strict=True)
    ]
    assert all(x == pytest.approx(77 * 650, abs=0.1) for x, _, _ in pts)
    assert max(z for _, _, z in pts) == pytest.approx(T, abs=1)
    assert min(z for _, _, z in pts) == pytest.approx(0, abs=50)


def test_changing_spacing_regenerates_lines_and_logs_operation(
    wigley_id: str, store: ShellStore
) -> None:
    view = apply_operation(wigley_id, SetFrameSpacing(zone_id="mid", spacing_mm=700), store)
    log.info("after set_frame_spacing: %.0f ms", view.compute_ms)
    mid = next(z for z in view.grid.frames.zones if z.id == "mid")
    assert mid.frame_spacing_mm == 700
    assert (mid.from_frame, mid.to_frame) == (31, 116)  # 92*650/700 = 85.4 -> 85
    mid_lines = [
        ln
        for ln in view.lines
        if ln.kind is GridLineKind.FRAME and 31 * 650 < ln.position_mm <= 31 * 650 + 85 * 700
    ]
    assert len(mid_lines) == 85
    ops = store.operations(wigley_id)
    assert [(o.seq, o.kind, o.params) for o in ops] == [
        (1, "set_frame_spacing", {"zone_id": "mid", "spacing_mm": 700.0})
    ]
    # persisted
    assert grid_view(wigley_id, store).grid == view.grid
