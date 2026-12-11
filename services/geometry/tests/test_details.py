"""Deep edits, part 2 (ADR 024): lightening holes and web-frame corner radius."""

from __future__ import annotations

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_schema import MemberKind, MemberOverride, OverrideMember


@pytest.fixture
def mid(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id


def test_holes_and_radius(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    before = {m.id: m for m in s.members}
    floor = next(m for m in s.members if m.kind is MemberKind.FLOOR)
    web = next(m for m in s.members if m.kind is MemberKind.WEB_FRAME)
    h = floor.web_height_mm or 500
    d = round(0.4 * h / 10) * 10
    apply_operation(
        mid,
        OverrideMember(member_id=floor.id, changes=MemberOverride(hole_diameter_mm=d)),
        store,
    )
    apply_operation(
        mid,
        OverrideMember(
            member_id=web.id,
            changes=MemberOverride(corner_radius_mm=600, hole_diameter_mm=200),
        ),
        store,
    )
    after = {m.id: m for m in structure(mid, store).members}
    f, w = after[floor.id], after[web.id]
    assert f.hole_diameter_mm == d and "hole_diameter_mm" in f.overridden
    assert f.area_m2 < before[floor.id].area_m2 - 0.5 * 3.14 * (d / 2000) ** 2
    assert w.corner_radius_mm == 600
    # Rounded corners add material at the inner corners, holes take it away: both change it.
    assert abs(w.area_m2 - before[web.id].area_m2) > 0.01
    # Hole diameter 0 removes the holes again.
    apply_operation(
        mid,
        OverrideMember(member_id=floor.id, changes=MemberOverride(hole_diameter_mm=0)),
        store,
    )
    again = {m.id: m for m in structure(mid, store).members}
    assert again[floor.id].area_m2 == pytest.approx(before[floor.id].area_m2, rel=1e-3)
