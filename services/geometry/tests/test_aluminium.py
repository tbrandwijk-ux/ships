"""Aluminium longitudinal style (ADR 044): double bottom, web rings, girders, pillars, details."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, get_grid, import_shell, structure
from keel_geometry.store import ShellStore
from keel_schema import (
    DetailKind,
    Material,
    MemberKind,
    SetFrameSpacing,
    SetGeneratorParams,
    SetLongitudinalSpacing,
    StructuralSystem,
    Structure,
    StructureStyle,
)


@pytest.fixture(scope="module")
def alu(hulls_dir_module: Path, tmp_path_factory: pytest.TempPathFactory) -> Structure:
    store = ShellStore(tmp_path_factory.mktemp("alu") / "data")
    data = (hulls_dir_module / "aluminium_block.step").read_bytes()
    sid = import_shell(data, "aluminium_block.step", store).id
    zones = get_grid(sid, store).frames.zones
    for z in zones:
        apply_operation(sid, SetFrameSpacing(zone_id=z.id, spacing_mm=600), store)
    apply_operation(sid, SetLongitudinalSpacing(y_spacing_mm=300, z_spacing_mm=300), store)
    params = structure(sid, store).params.model_copy(
        update={
            "material": Material.ALUMINIUM,
            "systems": {z.id: StructuralSystem.LONGITUDINAL for z in zones},
            "web_frame_every": 2,
            "drain_hole_radius_mm": 35,
        }
    )
    apply_operation(sid, SetGeneratorParams(params=params), store)
    return structure(sid, store)


@pytest.fixture(scope="module")
def hulls_dir_module() -> Path:
    return Path(__file__).parents[3] / "testdata" / "hulls"


def test_style_is_derived_from_material_and_system(alu: Structure) -> None:
    r = alu.resolved
    assert r.style is StructureStyle.ALUMINIUM_LONGITUDINAL
    assert r.bottom_thickness_mm == 8
    assert r.shell_thickness_mm == 6
    assert r.deck_thickness_mm == 5
    assert r.tank_top_thickness_mm == 7
    assert r.web_corner_radius_mm == 500


def test_members_of_the_double_bottom_and_deck(alu: Structure) -> None:
    kinds = Counter(m.kind for m in alu.members)
    assert kinds[MemberKind.TANK_TOP] == 1
    assert kinds[MemberKind.PILLAR] >= 2
    assert kinds[MemberKind.WEB_FRAME] >= 4
    ids = {m.id for m in alu.members}
    assert any(i.startswith("wtfloor:") for i in ids)
    assert any(i.startswith("keelbkt:") for i in ids)
    assert any(i.startswith("dgirder:") for i in ids)
    assert {"plate:bottom", "plate:hull", "plate:deck"} <= ids
    # Web rings only: no ordinary frames between them.
    assert kinds[MemberKind.FRAME] == 0
    # Every member has real geometry.
    assert all(m.volume_m3 > 0 for m in alu.members), [
        m.id for m in alu.members if m.volume_m3 <= 0
    ]


def test_thicknesses_per_part(alu: Structure) -> None:
    by_id = {m.id: m for m in alu.members}
    assert by_id["plate:bottom"].thickness_mm == 8
    assert by_id["plate:hull"].thickness_mm == 6
    assert by_id["plate:deck"].thickness_mm == 5
    assert by_id["girder:0"].thickness_mm == 8
    web = next(m for m in alu.members if m.kind is MemberKind.WEB_FRAME)
    assert web.thickness_mm == 5
    assert web.corner_radius_mm == 500
    wt = next(m for m in alu.members if m.id.startswith("wtfloor:"))
    assert wt.thickness_mm == 7


def test_details_like_the_example(alu: Structure) -> None:
    tank_top = next(m for m in alu.members if m.kind is MemberKind.TANK_TOP)
    marks = Counter(k.kind for k in tank_top.marks)
    assert marks[DetailKind.MANHOLE] >= 2
    assert marks[DetailKind.SLOT_WELD] >= 10
    wt_frames = {m.frame for m in alu.members if m.id.startswith("wtfloor:")}
    web = next(
        m for m in alu.members if m.kind is MemberKind.WEB_FRAME and m.frame not in wt_frames
    )
    web_marks = Counter(k.kind for k in web.marks)
    assert web_marks[DetailKind.LIGHTENING] >= 2
    assert web_marks[DetailKind.SLOT] >= 10
    assert web_marks[DetailKind.DRAIN] >= 2
    # Watertight floors stay closed.
    wt = next(m for m in alu.members if m.id.startswith("wtfloor:"))
    assert not [k for k in wt.marks if k.kind in (DetailKind.DRAIN, DetailKind.LIGHTENING)]


def test_bottom_longitudinals_are_cut_at_watertight_floors(alu: Structure) -> None:
    wt_x = {m.plane.position_mm for m in alu.members if m.id.startswith("wtfloor:") and m.plane}
    assert wt_x
    pieces = [m for m in alu.members if m.kind is MemberKind.LONGITUDINAL and ":b" in m.id]
    assert len(pieces) > len({p.id.split(":b")[0] for p in pieces})


def test_no_open_penetrations_at_bulkheads(alu: Structure) -> None:
    # Longitudinals end at bulkheads in this style, so nothing needs a collar.
    assert alu.open_penetrations == 0
