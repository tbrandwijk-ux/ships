"""Iteration 11 (ADR 030): change every member of a kind at once."""

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_geometry.structure.edits import EditError, Edits
from keel_schema import (
    MemberKind,
    MemberOverride,
    OverrideKind,
    OverrideMember,
    OverrideMembers,
)


def test_most_recent_change_wins_per_field() -> None:
    e = Edits()
    e.override("web:4", MemberOverride(web_height_mm=900, thickness_mm=12))
    e.override_kind(MemberKind.WEB_FRAME, None, MemberOverride(web_height_mm=1200))
    eff = e.effective("web:4", MemberKind.WEB_FRAME, "hull")
    assert eff is not None and eff.web_height_mm == 1200 and eff.thickness_mm == 12
    # A later change to the one member wins again.
    e.override("web:4", MemberOverride(web_height_mm=1000))
    eff = e.effective("web:4", MemberKind.WEB_FRAME, "hull")
    assert eff is not None and eff.web_height_mm == 1000
    # Other kinds and other bodies are not touched.
    e.override_kind(MemberKind.STIFFENER, "house1", MemberOverride(profile="HP 100x6"))
    assert e.effective("st:1", MemberKind.STIFFENER, "house2") is None


def test_kind_change_cannot_move_members() -> None:
    with pytest.raises(EditError):
        Edits().override_kind(MemberKind.FRAME, None, MemberOverride(frame=12))


def test_all_web_frames_get_the_new_height(hulls_dir: Path, store: ShellStore) -> None:
    sid = import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id
    webs = [m for m in structure(sid, store).members if m.kind is MemberKind.WEB_FRAME]
    assert len(webs) >= 2
    apply_operation(
        sid, OverrideMember(member_id=webs[0].id, changes=MemberOverride(thickness_mm=14)), store
    )
    apply_operation(
        sid,
        OverrideKind(member_kind=MemberKind.WEB_FRAME, changes=MemberOverride(web_height_mm=650)),
        store,
    )
    after = {m.id: m for m in structure(sid, store).members}
    for w in webs:
        assert after[w.id].web_height_mm == 650
    # Only the member's own change marks it as changed by hand.
    assert after[webs[0].id].overridden == ["thickness_mm"]
    assert after[webs[1].id].overridden == []


def test_one_change_to_several_selected_members(hulls_dir: Path, store: ShellStore) -> None:
    """ADR 031: Shift or ring selection applies one change to all selected members."""
    sid = import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id
    webs = [m for m in structure(sid, store).members if m.kind is MemberKind.WEB_FRAME][:2]
    apply_operation(
        sid,
        OverrideMembers(member_ids=[w.id for w in webs], changes=MemberOverride(thickness_mm=15)),
        store,
    )
    after = {m.id: m for m in structure(sid, store).members}
    assert all(after[w.id].thickness_mm == 15 for w in webs)
