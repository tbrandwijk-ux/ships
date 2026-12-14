"""Deterministic generator: a 20 m yacht and a cargo-ship midship from ~10 parameters."""

import logging
import math
from collections import Counter
from pathlib import Path

import pytest
from keel_geometry import grid as gridlib
from keel_geometry.analysis import bounding_box
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_geometry.structure import plan as planner
from keel_geometry.structure import profiles
from keel_geometry.testhulls.midship import MID_B, MID_BILGE_R, MID_D, MID_LEN, midship_block
from keel_geometry.testhulls.yacht import yacht
from keel_schema import (
    GeneratorParams,
    Material,
    MemberKind,
    SetFrameSpacing,
    SetGeneratorParams,
    StructuralSystem,
)

log = logging.getLogger("keel.regression")

ALL_LONGITUDINAL = {
    "aft": StructuralSystem.LONGITUDINAL,
    "mid": StructuralSystem.LONGITUDINAL,
    "fore": StructuralSystem.LONGITUDINAL,
}


def _import(name: str, hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / name).read_bytes(), name, store).id


# ---- planning (no kernel) -----------------------------------------------------------------


def test_profile_catalogue() -> None:
    assert profiles.get("HP 160x8").height_mm == 160
    assert profiles.smallest_with_height(profiles.ProfileType.HP, 150).designation == "HP 160x8"
    assert profiles.smallest_with_height(profiles.ProfileType.FB, 1e9).designation == "FB 200x15"
    with pytest.raises(KeyError):
        profiles.get("HP 999x9")


def test_resolve_defaults_yacht() -> None:
    bbox = bounding_box(yacht())
    grid = gridlib.default_grid(bbox)
    r = planner.resolve(GeneratorParams(), bbox, grid)
    assert r.shell_thickness_mm == 6  # 5.5 + 0.04 * 20 = 6.3
    assert r.deck_thickness_mm == 5
    assert r.frame_profile == "HP 120x6"
    assert set(r.systems.values()) == {StructuralSystem.TRANSVERSE}  # < 60 m
    assert r.girder_y_mm == [0.0]
    assert r.bulkhead_frames is not None and len(r.bulkhead_frames) == 3

    al = planner.resolve(GeneratorParams(material=Material.ALUMINIUM), bbox, grid)
    assert al.shell_thickness_mm == 8  # 6.3 * 1.25
    assert al.frame_profile is not None and al.frame_profile.startswith("FB")


def test_plan_counts_transverse_yacht() -> None:
    bbox = bounding_box(yacht())
    grid = gridlib.default_grid(bbox)  # 500 mm, frames 0..40
    r = planner.resolve(GeneratorParams(), bbox, grid)
    plans = planner.plan(r, bbox, grid)
    kinds = Counter(p.kind for p in plans)
    inner_frames = 39  # frames 1..39 lie inside the hull
    assert kinds[MemberKind.BULKHEAD] == 3
    assert (
        kinds[MemberKind.BULKHEAD] + kinds[MemberKind.WEB_FRAME] + kinds[MemberKind.FRAME]
        == inner_frames
    )
    assert kinds[MemberKind.LONGITUDINAL] == 0


def test_plan_longitudinal_midship() -> None:
    bbox = bounding_box(midship_block())
    grid = gridlib.default_grid(bbox)
    r = planner.resolve(GeneratorParams(systems=ALL_LONGITUDINAL), bbox, grid)
    plans = planner.plan(r, bbox, grid)
    kinds = Counter(p.kind for p in plans)
    assert kinds[MemberKind.FRAME] == 0
    assert kinds[MemberKind.LONGITUDINAL] > 0
    webs = sorted(p.frame for p in plans if p.kind is MemberKind.WEB_FRAME and p.frame)
    zone_of = {f.number: f.zone_id for f in gridlib.frames(grid.frames)}
    zones = {z.id: z for z in grid.frames.zones}
    assert all((f - zones[zone_of[f]].from_frame) % 4 == 0 for f in webs)


# ---- geometry ---------------------------------------------------------------------------


def test_yacht_full_structure(hulls_dir: Path, store: ShellStore) -> None:
    sid = _import("yacht20.step", hulls_dir, store)
    s = structure(sid, store)
    log.info("yacht20 structure: %d members in %.0f ms", len(s.members), s.compute_ms)
    kinds = Counter(m.kind for m in s.members)
    assert not s.issues
    assert kinds[MemberKind.SHELL_PLATE] == 1 and kinds[MemberKind.DECK_PLATE] == 1
    assert kinds[MemberKind.BULKHEAD] == 3
    assert kinds[MemberKind.FRAME] + kinds[MemberKind.WEB_FRAME] == 36
    assert kinds[MemberKind.GIRDER] == 1
    assert s.compute_ms < 10_000
    glb = store.members_mesh_path(sid).read_bytes()
    assert glb[:4] == b"glTF"
    for m in s.members:
        assert m.area_m2 and m.area_m2 > 0, m.id
    # Midship frames are rings along hull and deck, not filled sections.
    bhd = max(m.area_m2 or 0 for m in s.members if m.kind is MemberKind.BULKHEAD)
    mid_frames = [m for m in s.members if m.kind is MemberKind.FRAME and m.zone_id == "mid"]
    assert mid_frames and all((m.area_m2 or 0) < 0.3 * bhd for m in mid_frames)


def test_midship_geometry_matches_hand_values(hulls_dir: Path, store: ShellStore) -> None:
    sid = _import("midship.step", hulls_dir, store)
    # Hand values are for the plain section; detailing cut-outs are tested in test_detailing.
    plain = GeneratorParams(
        systems=ALL_LONGITUDINAL, slots=False, drain_hole_radius_mm=0, scallop_radius_mm=0
    )
    s = apply_and_get(sid, store, plain)
    log.info("midship structure: %d members in %.0f ms", len(s.members), s.compute_ms)
    by_kind: dict[MemberKind, list[float]] = {}
    for m in s.members:
        by_kind.setdefault(m.kind, []).append(m.area_m2 or 0)

    section = MID_B * MID_D - (4 - math.pi) / 2 * MID_BILGE_R**2  # mm2, two bilge corners
    for a in by_kind[MemberKind.BULKHEAD]:
        assert a * 1e6 == pytest.approx(section, rel=1e-4)

    # Centre girder: height x full block length.
    girder = next(m for m in s.members if m.id == "girder:0")
    assert girder.area_m2 == pytest.approx(MID_LEN * s.resolved.girder_height_mm / 1e6, rel=1e-4)  # type: ignore[operator]

    # Web frame ring: section minus the inward offset of depth h (rounded corners).
    h = s.resolved.web_frame_height_mm or 0
    inner = (MID_B - 2 * h) * (MID_D - 2 * h) - (4 - math.pi) / 2 * (MID_BILGE_R - h) ** 2
    for a in by_kind[MemberKind.WEB_FRAME]:
        assert a * 1e6 == pytest.approx(section - inner, rel=2e-3)

    assert len(by_kind[MemberKind.LONGITUDINAL]) > 10
    assert MemberKind.FRAME not in by_kind


def apply_and_get(sid: str, store: ShellStore, params: GeneratorParams):  # type: ignore[no-untyped-def]
    apply_operation(sid, SetGeneratorParams(params=params), store)
    return structure(sid, store)


def test_regenerates_after_grid_change(hulls_dir: Path, store: ShellStore) -> None:
    sid = _import("midship.step", hulls_dir, store)
    before = structure(sid, store)
    apply_operation(sid, SetFrameSpacing(zone_id="mid", spacing_mm=800), store)
    after = structure(sid, store)
    assert after.state_key != before.state_key
    assert after.members != before.members
    assert structure(sid, store) is not None  # cached path
