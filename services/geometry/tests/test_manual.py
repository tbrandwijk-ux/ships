"""Hand-placed plates and stiffeners on any plane, with bounds (ADR 015)."""

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure, vessel_state
from keel_geometry.store import ShellStore
from keel_geometry.structure.edits import EditError
from keel_schema import AddMember, MemberKind, MemberSource, PlaneAxis


@pytest.fixture
def mid(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id


def _add(sid: str, store: ShellStore, **kw: object) -> str:
    apply_operation(sid, AddMember(**kw), store)  # type: ignore[arg-type]
    return f"manual:{len(store.operations(sid))}"


def _frame_x(sid: str, store: ShellStore, number: int) -> float:
    from keel_geometry import grid as gridlib

    return gridlib.frame_x(vessel_state(sid, store).grid.frames, number)


def test_platform_between_frames(mid: str, store: ShellStore) -> None:
    bbox = store.get(mid).bbox
    z = bbox.min.z + 0.4 * (bbox.max.z - bbox.min.z)
    f0, f1 = 100, 110
    mid_id = _add(
        mid,
        store,
        member_kind=MemberKind.BULKHEAD,
        axis=PlaneAxis.Z,
        position_mm=z,
        thickness_mm=8,
        from_frame=f0,
        to_frame=f1,
    )
    m = next(m for m in structure(mid, store).members if m.id == mid_id)
    assert m.source is MemberSource.MANUAL
    assert m.name.startswith("Platform z")
    assert m.plane is not None and m.plane.axis is PlaneAxis.Z
    length = _frame_x(mid, store, f1) - _frame_x(mid, store, f0)
    assert m.area_m2 is not None and m.volume_m3 is not None
    # The platform spans the frames; its area is length x breadth at that height.
    assert m.area_m2 * 1e6 / length < bbox.max.y - bbox.min.y + 1
    assert m.volume_m3 == pytest.approx(m.area_m2 * 8 / 1000, rel=1e-3)


def test_longitudinal_bulkhead_bounded_in_z(mid: str, store: ShellStore) -> None:
    bbox = store.get(mid).bbox
    z_top = bbox.min.z + 0.5 * (bbox.max.z - bbox.min.z)
    full_id = _add(mid, store, member_kind=MemberKind.BULKHEAD, axis=PlaneAxis.Y, position_mm=1000)
    low_id = _add(
        mid,
        store,
        member_kind=MemberKind.BULKHEAD,
        axis=PlaneAxis.Y,
        position_mm=-1000,
        z_max_mm=z_top,
    )
    members = {m.id: m for m in structure(mid, store).members}
    full, low = members[full_id], members[low_id]
    assert full.name.startswith("Longitudinal bulkhead y")
    assert full.area_m2 is not None and low.area_m2 is not None
    assert 0.2 * full.area_m2 < low.area_m2 < 0.8 * full.area_m2


def test_bounded_longitudinal_stiffener(mid: str, store: ShellStore) -> None:
    bbox = store.get(mid).bbox
    z = bbox.min.z + 0.5 * (bbox.max.z - bbox.min.z)
    full_id = _add(mid, store, member_kind=MemberKind.LONGITUDINAL, axis=PlaneAxis.Z, position_mm=z)
    part_id = _add(
        mid,
        store,
        member_kind=MemberKind.LONGITUDINAL,
        axis=PlaneAxis.Z,
        position_mm=z + 300,
        from_frame=100,
        to_frame=120,
        profile="HP 140x7",
    )
    members = {m.id: m for m in structure(mid, store).members}
    full, part = members[full_id], members[part_id]
    assert part.profile is not None and part.profile.designation == "HP 140x7"
    assert full.volume_m3 is not None and part.volume_m3 is not None
    assert part.volume_m3 < full.volume_m3


@pytest.mark.parametrize(
    "kw",
    [
        dict(axis=PlaneAxis.Z, position_mm=1000, from_frame=110, to_frame=100),
        dict(axis=PlaneAxis.Z, position_mm=1000, z_max_mm=2000),
        dict(axis=PlaneAxis.Y, position_mm=0, y_min_mm=0),
        dict(axis=PlaneAxis.Y, position_mm=0, z_min_mm=3000, z_max_mm=2000),
        dict(frame=120, from_frame=100),
    ],
)
def test_invalid_bounds_are_rejected(mid: str, store: ShellStore, kw: dict[str, object]) -> None:
    with pytest.raises(EditError):
        apply_operation(mid, AddMember(member_kind=MemberKind.BULKHEAD, **kw), store)  # type: ignore[arg-type]
    assert store.operations(mid) == []


def test_bound_by_another_member_follows_it(mid: str, store: ShellStore) -> None:
    from keel_schema import Bound, MemberOverride, OverrideMember

    bbox = store.get(mid).bbox
    height = bbox.max.z - bbox.min.z
    platform = _add(
        mid,
        store,
        member_kind=MemberKind.BULKHEAD,
        axis=PlaneAxis.Z,
        position_mm=bbox.min.z + 0.5 * height,
    )
    # A longitudinal bulkhead from the bottom up to the platform.
    lbhd = _add(
        mid,
        store,
        member_kind=MemberKind.BULKHEAD,
        axis=PlaneAxis.Y,
        position_mm=1000,
        z_max_mm=bbox.max.z,  # the reference wins over the number
        bound_refs={Bound.Z_MAX: platform},
    )
    before = next(m for m in structure(mid, store).members if m.id == lbhd)
    # Move the platform down: the bulkhead follows.
    apply_operation(
        mid,
        OverrideMember(
            member_id=platform,
            changes=MemberOverride(position_mm=bbox.min.z + 0.25 * height),
        ),
        store,
    )
    after = next(m for m in structure(mid, store).members if m.id == lbhd)
    assert before.area_m2 is not None and after.area_m2 is not None
    assert after.area_m2 < 0.75 * before.area_m2


def test_bound_refs_are_checked(mid: str, store: ShellStore) -> None:
    from keel_schema import Bound

    platform = _add(mid, store, member_kind=MemberKind.BULKHEAD, axis=PlaneAxis.Z, position_mm=4000)
    with pytest.raises(EditError, match="Unknown member"):
        apply_operation(
            mid,
            AddMember(
                member_kind=MemberKind.BULKHEAD,
                axis=PlaneAxis.Y,
                position_mm=0,
                bound_refs={Bound.Z_MAX: "nope"},
            ),
            store,
        )
    with pytest.raises(EditError, match="can't give"):
        apply_operation(
            mid,
            AddMember(
                member_kind=MemberKind.BULKHEAD,
                axis=PlaneAxis.Y,
                position_mm=0,
                bound_refs={Bound.FROM_FRAME: platform},
            ),
            store,
        )


def test_generated_stiffening_is_cut_around_a_placed_platform(mid: str, store: ShellStore) -> None:
    bbox = store.get(mid).bbox
    z = bbox.min.z + 0.5 * (bbox.max.z - bbox.min.z)
    before = {m.id: m for m in structure(mid, store).members}
    _add(
        mid,
        store,
        member_kind=MemberKind.BULKHEAD,
        axis=PlaneAxis.Z,
        position_mm=z,
        thickness_mm=10,
        from_frame=100,
        to_frame=120,
    )
    after = {m.id: m for m in structure(mid, store).members}
    x0, x1 = _frame_x(mid, store, 100), _frame_x(mid, store, 120)
    inside = outside = 0
    for mid_id, m in before.items():
        if m.kind not in (MemberKind.FRAME, MemberKind.WEB_FRAME) or m.plane is None:
            continue
        a, b = m.volume_m3, after[mid_id].volume_m3
        assert a is not None and b is not None
        if x0 + 1 < m.plane.position_mm < x1 - 1:
            inside += 1
            assert b < a  # intercostal: a strip of platform thickness is cut out
        elif not x0 - 50 < m.plane.position_mm < x1 + 50:
            outside += 1
            assert b == pytest.approx(a)
    assert inside > 5 and outside > 5
