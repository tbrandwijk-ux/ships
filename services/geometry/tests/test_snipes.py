"""Snipes at the free ends of stiffeners (ADR 026)."""

from __future__ import annotations

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_schema import MemberKind, MemberOverride, OverrideMember


@pytest.fixture
def mid(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id


def test_snipe_takes_material_off_both_ends(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    before = {m.id: m for m in s.members}
    frame = next(m for m in s.members if m.kind is MemberKind.FRAME)
    longs = [m for m in s.members if m.kind is MemberKind.LONGITUDINAL]
    targets = [frame.id] + ([longs[0].id] if longs else [])
    for t in targets:
        apply_operation(
            mid,
            OverrideMember(member_id=t, changes=MemberOverride(snipe_angle_deg=30)),
            store,
        )
    after = {m.id: m for m in structure(mid, store).members}
    for t in targets:
        assert after[t].snipe_angle_deg == 30 and "snipe_angle_deg" in after[t].overridden
        lost = (before[t].volume_m3 or 0) - (after[t].volume_m3 or 0)
        assert lost > 0, t
        # A snipe takes a small triangle, not a large part of the member.
        assert lost < 0.2 * (before[t].volume_m3 or 0), t
