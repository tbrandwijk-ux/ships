"""Detailing (ADR 040): slots for longitudinals, drain holes and weld scallops."""

from __future__ import annotations

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_geometry.structure.detail import _drain_positions
from keel_geometry.structure.geometry import collar_lap
from keel_geometry.structure.production import split_wide
from keel_schema import (
    Cutout,
    DetailKind,
    MarkProductionReady,
    MemberKind,
    MemberOverride,
    OverrideMember,
    PlatePiece,
    SetGeneratorParams,
    StructuralSystem,
    Structure,
)


@pytest.fixture
def mid(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id


def test_drain_positions_per_bay() -> None:
    # Girder at 0, bottom longitudinals at +-600 and +-1200: one hole per bay, plus outboard.
    assert _drain_positions([-1200, -600, 0, 600, 1200], True) == (
        -1500,
        -900,
        -300,
        300,
        900,
        1500,
    )
    # No longitudinals: every 600 mm, not within 150 mm of the centre girder.
    assert _drain_positions([0], False, half=1300) == (-900, -300, 300, 900)


def test_details_take_material_out(mid: str, store: ShellStore) -> None:
    # Longitudinal framing midships, so longitudinals pass through the web frames.
    s = structure(mid, store)
    longitudinal = s.params.model_copy(update={"systems": {"mid": StructuralSystem.LONGITUDINAL}})
    apply_operation(mid, SetGeneratorParams(params=longitudinal), store)
    s = structure(mid, store)
    with_details = {m.id: m for m in s.members}
    params = s.params.model_copy(
        update={"slots": False, "drain_hole_radius_mm": 0, "scallop_radius_mm": 0}
    )
    apply_operation(mid, SetGeneratorParams(params=params), store)
    plain = {m.id: m for m in structure(mid, store).members}

    floors = [i for i, m in plain.items() if m.kind is MemberKind.FLOOR]
    assert floors
    # Drain holes (R 50) and scallops (R 35) at the shell: every floor loses some area.
    for i in floors:
        assert with_details[i].area_m2 < plain[i].area_m2 - 0.002
    assert any(m.kind is MemberKind.LONGITUDINAL for m in plain.values())
    # Slots: web frames in the longitudinal zone lose the slot areas.
    webs = [i for i, m in plain.items() if m.kind is MemberKind.WEB_FRAME and m.zone_id == "mid"]
    assert webs
    assert all(with_details[i].area_m2 < plain[i].area_m2 - 0.002 for i in webs)


def test_marks_collars_and_penetrations(mid: str, store: ShellStore) -> None:
    # ADR 042: every detail comes with a mark; collars close the open penetrations.
    s = structure(mid, store)
    longitudinal = s.params.model_copy(update={"systems": {"mid": StructuralSystem.LONGITUDINAL}})
    apply_operation(mid, SetGeneratorParams(params=longitudinal), store)
    s = structure(mid, store)
    kinds = {mk.kind for m in s.members for mk in m.marks}
    assert {DetailKind.SLOT, DetailKind.DRAIN, DetailKind.SCALLOP} <= kinds
    assert s.open_penetrations > 0
    bulkheads = {m.id: m for m in s.members if m.kind is MemberKind.BULKHEAD}
    with_collars = s.params.model_copy(update={"collars": True})
    apply_operation(mid, SetGeneratorParams(params=with_collars), store)
    s = structure(mid, store)
    assert s.open_penetrations == 0
    collared = [m for m in s.members if any(mk.kind is DetailKind.COLLAR for mk in m.marks)]
    assert collared and all(m.kind is MemberKind.BULKHEAD for m in collared)
    # The collar plate adds more steel than the slot takes away.
    for m in collared:
        before = bulkheads[m.id]
        assert m.volume_m3 is not None and before.volume_m3 is not None
        assert m.volume_m3 > before.volume_m3


def test_collar_lap_follows_iacs_csr() -> None:
    # ADR 043: overlap at least 3x the collar thickness, need not exceed 50 mm.
    assert collar_lap(8.0) == 24.0
    assert collar_lap(12.0) == 36.0
    assert collar_lap(20.0) == 50.0
    assert collar_lap(8.0, 40.0) == 40.0  # set by hand


def test_thicker_collar_adds_steel(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    params = s.params.model_copy(
        update={"systems": {"mid": StructuralSystem.LONGITUDINAL}, "collars": True}
    )
    apply_operation(mid, SetGeneratorParams(params=params), store)
    s = structure(mid, store)
    before = {m.id: m.volume_m3 for m in s.members if m.kind is MemberKind.BULKHEAD}
    thick = s.params.model_copy(update={"collar_thickness_mm": 30.0, "collar_lap_mm": 50.0})
    apply_operation(mid, SetGeneratorParams(params=thick), store)
    s = structure(mid, store)
    after = {m.id: m.volume_m3 for m in s.members if m.kind is MemberKind.BULKHEAD}
    grown = [k for k, v in after.items() if (v or 0) > (before.get(k) or 0)]
    assert grown


def test_cutout_on_a_member(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    web = next(m for m in s.members if m.kind is MemberKind.WEB_FRAME)
    assert web.area_m2 is not None
    # A 600 x 400 manhole with R100 corners, low in the floor area, on the centre line.
    hole = Cutout(u_mm=0, v_mm=web_floor_z(s), width_mm=600, height_mm=400, radius_mm=100)
    apply_operation(
        mid,
        OverrideMember(member_id=web.id, changes=MemberOverride(cutouts=[hole])),
        store,
    )
    after = next(m for m in structure(mid, store).members if m.id == web.id)
    assert after.cutouts == [hole]
    assert any(mk.kind is DetailKind.CUTOUT for mk in after.marks)
    assert after.area_m2 is not None and after.area_m2 < web.area_m2 - 0.15


def web_floor_z(s: Structure) -> float:
    hull = next(b for b in s.bodies if b.id == "hull")
    return hull.bbox.min.z + 450


def test_production_ready_is_cleared_by_a_later_change(mid: str, store: ShellStore) -> None:
    assert not structure(mid, store).production_ready
    apply_operation(mid, MarkProductionReady(), store)
    assert structure(mid, store).production_ready
    s = structure(mid, store)
    apply_operation(mid, SetGeneratorParams(params=s.params.model_copy()), store)
    assert not structure(mid, store).production_ready


def test_split_wide_plates() -> None:
    p = PlatePiece(
        id="K-3",
        part="shell",
        strake="K",
        x0_mm=0,
        x1_mm=6000,
        area_m2=22.8,
        length_mm=6000,
        width_mm=3800,
        block="B1",
    )
    out = split_wide([p], 2000)
    assert [q.id for q in out] == ["K-3a", "K-3b"]
    assert all(q.width_mm == 1900 for q in out)
