"""Iteration 3: hand edits, operation log, undo/redo.

Done criterion: a manual change survives changing the frame spacing.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from keel_geometry import grid as gridlib
from keel_geometry.app import create_app
from keel_geometry.service import (
    apply_operation,
    import_shell,
    operations,
    redo,
    rollback,
    structure,
    undo,
    vessel_state,
)
from keel_geometry.store import ShellStore
from keel_geometry.structure.edits import EditError
from keel_schema import (
    AddMember,
    DeleteMember,
    GeneratorParams,
    MemberKind,
    MemberOverride,
    MemberSource,
    OverrideMember,
    PlaneAxis,
    RestoreMember,
    SetFrameSpacing,
    SetGeneratorParams,
    StructuralSystem,
)


@pytest.fixture
def mid(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id


def _members(sid: str, store: ShellStore) -> dict[str, object]:
    return {m.id: m for m in structure(sid, store).members}


def test_override_survives_frame_spacing_change(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    web = next(m for m in s.members if m.kind is MemberKind.WEB_FRAME)
    frame = next(m for m in s.members if m.kind is MemberKind.FRAME)
    apply_operation(
        mid, OverrideMember(member_id=web.id, changes=MemberOverride(thickness_mm=14)), store
    )
    apply_operation(
        mid, OverrideMember(member_id=frame.id, changes=MemberOverride(profile="HP 300x12")), store
    )
    apply_operation(mid, SetFrameSpacing(zone_id="mid", spacing_mm=700), store)

    after = {m.id: m for m in structure(mid, store).members}
    assert after[web.id].thickness_mm == 14
    assert after[web.id].overridden == ["thickness_mm"]
    assert after[frame.id].profile is not None
    assert after[frame.id].profile.designation == "HP 300x12"
    # The frame stays on its frame number, which moved with the new spacing.
    grid = vessel_state(mid, store).grid
    assert after[frame.id].plane is not None
    assert after[frame.id].plane.position_mm == gridlib.frame_x(grid.frames, frame.frame or 0)


def test_delete_restore_and_undo_redo(mid: str, store: ShellStore) -> None:
    first = next(m for m in structure(mid, store).members if m.kind is MemberKind.FRAME)
    apply_operation(mid, DeleteMember(member_id=first.id), store)
    s = structure(mid, store)
    assert first.id not in {m.id for m in s.members}
    assert s.deleted == [first.id]

    undo(mid, store)
    assert first.id in {m.id for m in structure(mid, store).members}
    view = redo(mid, store)
    assert view.history is not None and view.history.can_undo and not view.history.can_redo
    assert first.id not in {m.id for m in structure(mid, store).members}

    apply_operation(mid, RestoreMember(member_id=first.id), store)
    assert first.id in {m.id for m in structure(mid, store).members}


def test_new_operation_after_undo_discards_redo(mid: str, store: ShellStore) -> None:
    apply_operation(mid, SetFrameSpacing(zone_id="mid", spacing_mm=700), store)
    undo(mid, store)
    view = apply_operation(mid, SetFrameSpacing(zone_id="mid", spacing_mm=800), store)
    assert view.history is not None and not view.history.can_redo
    ops = operations(mid, store)
    assert [(o.seq, o.active) for o in ops] == [(1, False), (2, True)]
    zones = {z.id: z for z in vessel_state(mid, store).grid.frames.zones}
    assert zones["mid"].frame_spacing_mm == 800


def test_add_member_follows_its_frame(mid: str, store: ShellStore) -> None:
    grid = vessel_state(mid, store).grid
    target = gridlib.frames(grid.frames)[20].number
    apply_operation(mid, AddMember(member_kind=MemberKind.BULKHEAD, frame=target), store)
    added = [m for m in structure(mid, store).members if m.source is MemberSource.MANUAL]
    assert len(added) == 1 and added[0].kind is MemberKind.BULKHEAD and added[0].frame == target
    # It replaces whatever was generated on that frame.
    on_frame = [m for m in structure(mid, store).members if m.frame == target]
    assert [m.id for m in on_frame] == [added[0].id]

    apply_operation(mid, SetFrameSpacing(zone_id="aft", spacing_mm=600), store)
    grid = vessel_state(mid, store).grid
    moved = next(m for m in structure(mid, store).members if m.id == added[0].id)
    assert moved.plane is not None
    assert moved.plane.position_mm == gridlib.frame_x(grid.frames, target)


def test_move_and_add_longitudinal(mid: str, store: ShellStore) -> None:
    apply_operation(
        mid,
        SetGeneratorParams(params=GeneratorParams(systems={"mid": StructuralSystem.LONGITUDINAL})),
        store,
    )
    girder = next(m for m in structure(mid, store).members if m.id == "girder:5000")
    apply_operation(
        mid, OverrideMember(member_id=girder.id, changes=MemberOverride(position_mm=4000)), store
    )
    apply_operation(
        mid,
        AddMember(member_kind=MemberKind.LONGITUDINAL, axis=PlaneAxis.Z, position_mm=7300),
        store,
    )
    members = {m.id: m for m in structure(mid, store).members}
    assert members[girder.id].plane is not None
    assert members[girder.id].plane.position_mm == 4000
    manual = [m for m in members.values() if m.source is MemberSource.MANUAL]
    assert manual[0].plane is not None and manual[0].plane.position_mm == 7300
    assert (manual[0].area_m2 or 0) > 0


def test_invalid_edits_are_rejected(mid: str, store: ShellStore) -> None:
    with pytest.raises(EditError):
        apply_operation(mid, AddMember(member_kind=MemberKind.BULKHEAD, frame=9999), store)
    with pytest.raises(KeyError):
        apply_operation(
            mid, OverrideMember(member_id="frame:100", changes=MemberOverride(profile="X")), store
        )
    assert operations(mid, store) == []


def test_api_undo_redo_and_errors(mid: str, store: ShellStore) -> None:
    client = TestClient(create_app(store, demo_hull=None))
    url = f"/api/shells/{mid}"
    res = client.post(f"{url}/operations", json={"kind": "delete_member", "member_id": "bhd:120"})
    assert res.status_code == 200 and res.json()["history"]["can_undo"]
    assert client.post(f"{url}/undo").json()["history"]["can_redo"]
    assert client.post(f"{url}/redo").json()["history"]["head"] == 1
    bad = client.post(
        f"{url}/operations",
        json={"kind": "override_member", "member_id": "x", "changes": {"profile": "HP 1x1"}},
    )
    assert bad.status_code == 422
    assert client.post("/api/shells/nope/undo").status_code == 404
    ops = client.get(f"{url}/operations").json()
    assert [o["kind"] for o in ops] == ["delete_member"]


def test_transverse_member_off_its_frame(mid: str, store: ShellStore) -> None:
    """Free placement (ADR 014 phase B): an offset from the frame, which still follows the
    frame when the spacing changes."""
    s = structure(mid, store)
    bhd = next(m for m in s.members if m.kind is MemberKind.BULKHEAD)
    assert bhd.frame is not None
    apply_operation(
        mid, OverrideMember(member_id=bhd.id, changes=MemberOverride(offset_mm=150)), store
    )
    moved = structure(mid, store).members
    m = next(x for x in moved if x.id == bhd.id)
    grid = vessel_state(mid, store).grid
    assert m.plane is not None
    assert m.plane.position_mm == pytest.approx(gridlib.frame_x(grid.frames, bhd.frame) + 150)
    assert "offset_mm" in m.overridden and "+150" in m.name
    assert m.volume_m3 and m.volume_m3 > 0
    apply_operation(mid, SetFrameSpacing(zone_id="mid", spacing_mm=700), store)
    grid = vessel_state(mid, store).grid
    m = next(x for x in structure(mid, store).members if x.id == bhd.id)
    assert m.plane is not None
    assert m.plane.position_mm == pytest.approx(gridlib.frame_x(grid.frames, bhd.frame) + 150)


def test_rollback_moves_head_in_one_step(mid: str, store: ShellStore) -> None:
    for spacing in (600, 650, 700):
        apply_operation(mid, SetFrameSpacing(zone_id="mid", spacing_mm=spacing), store)
    view = rollback(mid, store, 1)
    assert view.history is not None and view.history.head == 1 and view.history.can_redo
    zones = {z.id: z for z in vessel_state(mid, store).grid.frames.zones}
    assert zones["mid"].frame_spacing_mm == 600
    assert [o.active for o in operations(mid, store)] == [True, False, False]
    rollback(mid, store, 3)
    zones = {z.id: z for z in vessel_state(mid, store).grid.frames.zones}
    assert zones["mid"].frame_spacing_mm == 700

    # A new operation after a rollback replaces the later entries for good.
    rollback(mid, store, 1)
    apply_operation(mid, SetFrameSpacing(zone_id="mid", spacing_mm=800), store)
    ops = operations(mid, store)
    assert [o.discarded for o in ops] == [False, True, True, False]
    with pytest.raises(ValueError):
        rollback(mid, store, 2)
    with pytest.raises(ValueError):
        rollback(mid, store, 9)


def test_api_rollback(mid: str, store: ShellStore) -> None:
    client = TestClient(create_app(store, demo_hull=None))
    apply_operation(mid, SetFrameSpacing(zone_id="mid", spacing_mm=600), store)
    r = client.post(f"/api/shells/{mid}/rollback", json={"seq": 0})
    assert r.status_code == 200 and r.json()["history"]["head"] == 0
    assert client.post(f"/api/shells/{mid}/rollback", json={"seq": 5}).status_code == 422
