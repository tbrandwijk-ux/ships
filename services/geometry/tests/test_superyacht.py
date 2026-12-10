"""Superyacht test hull: generator, committed STEP file, import and grid (ADR 011)."""

from pathlib import Path

import pytest
from build123d import Box, Compound, Pos, export_step, import_step
from keel_geometry.analysis import is_closed
from keel_geometry.service import grid_view, import_shell
from keel_geometry.store import ShellStore
from keel_geometry.testhulls.superyacht import DEFAULT, hull_point, superyacht
from keel_schema import GridLineKind, ShellPartKind

PARTS = ["hull", "deckhouse_main", "deckhouse_upper"]


@pytest.fixture(scope="module")
def yacht() -> Compound:
    return superyacht()


def _part(yacht: Compound, label: str):  # type: ignore[no-untyped-def]
    return next(c for c in yacht.children if c.label == label)


def test_named_closed_valid_solids(yacht: Compound) -> None:
    assert [c.label for c in yacht.children] == PARTS
    for child in yacht.children:
        assert child.is_valid, child.label
        assert all(is_closed(s) for s in child.shells()), child.label
        assert child.volume > 0, child.label


def test_main_dimensions(yacht: Compound) -> None:
    bb = _part(yacht, "hull").bounding_box()
    lo, hi = bb.min, bb.max
    assert pytest.approx(0, abs=1) == lo.X
    assert pytest.approx(DEFAULT.loa, abs=1) == hi.X
    assert pytest.approx(DEFAULT.half_beam_deck, rel=1e-3) == hi.Y
    assert pytest.approx(-DEFAULT.half_beam_deck, rel=1e-3) == lo.Y
    assert pytest.approx(0, abs=20) == lo.Z  # surface fit may dip a little
    assert pytest.approx(DEFAULT.depth_fwd, abs=1) == hi.Z


def test_plausible_displacement(yacht: Compound) -> None:
    # ASSUMPTION (ADR 011): a 50 m displacement motor yacht displaces roughly 450-700 t.
    hull = _part(yacht, "hull")
    T = DEFAULT.draft
    below = hull.intersect(Pos(DEFAULT.loa / 2, 0, T / 2) * Box(2 * DEFAULT.loa, 20_000, T))
    volume_m3 = sum(s.volume for s in below.solids()) / 1e9
    assert 450 < volume_m3 < 700
    block = volume_m3 / (DEFAULT.loa / 1000 * 2 * DEFAULT.half_beam / 1000 * T / 1000)
    assert 0.40 < block < 0.60


def test_deckhouses_sit_on_deck(yacht: Compound) -> None:
    hull = _part(yacht, "hull")
    main = _part(yacht, "deckhouse_main")
    upper = _part(yacht, "deckhouse_upper")
    # The main house underside follows the sheered deck: no overlap with the hull.
    assert sum(s.volume for s in main.intersect(hull).solids()) == pytest.approx(0, abs=1e6)
    assert main.distance_to(hull) == pytest.approx(0, abs=1e-3)
    upper_bottom, main_top = upper.bounding_box().min.Z, main.bounding_box().max.Z
    assert upper_bottom == pytest.approx(main_top, abs=1e-3)


def test_sections_flare_forward_and_wall_side_amidships() -> None:
    # Amidships the topsides are near vertical, forward the deck is wider than the bilge.
    _, y_bilge, _ = hull_point(0.45, 0.55)
    _, y_deck, _ = hull_point(0.45, 1.0)
    assert y_deck - y_bilge == pytest.approx(DEFAULT.half_beam_deck - DEFAULT.half_beam)
    _, y_bilge_fwd, _ = hull_point(0.85, 0.55)
    _, y_deck_fwd, _ = hull_point(0.85, 1.0)
    assert y_deck_fwd > 1.3 * y_bilge_fwd
    # Stem and keel lie on the centreline.
    assert hull_point(1.0, 0.5)[1] == pytest.approx(0)
    assert hull_point(0.5, 0.0)[1] == pytest.approx(0)


def test_committed_step_matches_generator(tmp_path: Path, hulls_dir: Path, yacht) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "superyacht.step"
    export_step(yacht, str(path), timestamp="2026-01-01T00:00:00")
    assert path.read_bytes() == (hulls_dir / "superyacht.step").read_bytes(), (
        "testdata/hulls/superyacht.step is stale: run `uv run keel-testhulls`"
    )


def test_step_keeps_part_names(hulls_dir: Path) -> None:
    shape = import_step(hulls_dir / "superyacht.step")
    assert [c.label for c in shape.children] == PARTS


def test_import_and_grid(hulls_dir: Path, store: ShellStore) -> None:
    data = (hulls_dir / "superyacht.step").read_bytes()
    shell = import_shell(data, "superyacht.step", store)
    assert shell.stats.closed
    assert shell.stats.solid_count == 3
    assert not shell.issues
    parts = {p.kind: p for p in shell.parts}
    # Main deck, main-house top and upper-house top.
    assert parts[ShellPartKind.DECK].face_count == 3

    view = grid_view(shell.id, store)
    frames = [ln for ln in view.lines if ln.kind is GridLineKind.FRAME]
    assert len(frames) > 60  # ~50 m at 450-650 mm frame spacing
    assert any(ln.label == "CL" for ln in view.lines)
    # A frame through the deckhouses cuts the hull and both houses: keel to house top.
    mid = min(frames, key=lambda ln: abs(ln.position_mm - 25_000))
    zs = [z for poly in mid.polylines for z in poly[2::3]]
    assert min(zs) == pytest.approx(0, abs=50)
    assert max(zs) == pytest.approx(10_100, abs=1)


def test_generator_uses_hull_solid_and_main_deck(yacht: Compound) -> None:
    from keel_geometry.structure.generate import as_solid

    hull = as_solid(yacht)
    assert hull is not None
    assert hull.volume == pytest.approx(_part(yacht, "hull").volume)


def test_all_shell_and_deck_plating_is_solid(hulls_dir: Path) -> None:
    """The exported hull sides and main deck are C0 B-splines that OCCT can't thicken in one
    piece; split at their C0 knots they must all become real solids (no mesh-only parts)."""
    from keel_geometry.structure import geometry
    from keel_geometry.structure.generate import _plate_faces

    shape = import_step(hulls_dir / "superyacht.step")
    faces = _plate_faces(shape, None)  # type: ignore[arg-type]
    for part, fs in faces.items():
        g = geometry.thicken_faces(fs, f"plate:{part.value}", -10.0)
        assert g.mesh_only == 0, part
        assert g.volume_mm3 == pytest.approx(g.area_mm2 * 10.0, rel=0.03)
