"""Copying member edits and templates (ADR 025)."""

from __future__ import annotations

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_schema import (
    ApplyTemplate,
    CopyMemberEdits,
    MemberKind,
    MemberOverride,
    OverrideMember,
    SaveTemplate,
)


@pytest.fixture
def mid(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id


def test_copy_and_template(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    brackets = sorted(
        (m for m in s.members if m.id.startswith("bkt:bottom:")), key=lambda m: m.frame or 0
    )
    a, b, c, d = (m.id for m in brackets[:4])
    arm = (brackets[0].arm_mm or 0) + 100
    apply_operation(
        mid, OverrideMember(member_id=a, changes=MemberOverride(arm_mm=arm, offset_mm=50)), store
    )
    apply_operation(mid, CopyMemberEdits(member_id=a, targets=[b, c]), store)
    apply_operation(
        mid, SaveTemplate(name="Grote knie", member_id=a, member_kind=MemberKind.BRACKET), store
    )
    apply_operation(mid, ApplyTemplate(name="Grote knie", targets=[d]), store)
    out = structure(mid, store)
    by_id = {m.id: m for m in out.members}
    for target in (b, c, d):
        assert by_id[target].arm_mm == arm
        assert "offset_mm" not in by_id[target].overridden  # the place is not copied
    assert [t.name for t in out.templates] == ["Grote knie"]
    assert out.templates[0].changes.arm_mm == arm
    assert out.templates[0].changes.offset_mm is None
