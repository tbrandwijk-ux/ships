"""Frame connections (ADR 022): floors, deck beams and brackets from one frame ring."""

from __future__ import annotations

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_schema import (
    ConnectionRange,
    ConnectionType,
    GeneratorParams,
    Joint,
    MemberKind,
    MemberOverride,
    OverrideMember,
    SetGeneratorParams,
)


@pytest.fixture
def mid(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id


def test_default_frames_get_floor_beam_and_brackets(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    frame = next(m for m in s.members if m.kind is MemberKind.FRAME)
    n = frame.frame
    ids = {m.id: m for m in s.members}
    for part in (f"beam:{n}", f"floor:{n}", f"bkt:deck:{n}", f"bkt:bottom:{n}"):
        assert part in ids, part
        assert ids[part].volume_m3 > 0
    # Brackets are solids of plate thickness, roughly arm^2/2 per side.
    bkt = ids[f"bkt:deck:{n}"]
    assert bkt.kind is MemberKind.BRACKET and bkt.thickness_mm is not None
    assert 0.02 < bkt.area_m2 < 2.0


def test_range_makes_frames_continuous_again(mid: str, store: ShellStore) -> None:
    s = structure(mid, store)
    frames = sorted(m.frame for m in s.members if m.kind is MemberKind.FRAME and m.frame)
    lo, hi = frames[0], frames[2]
    apply_operation(
        mid,
        SetGeneratorParams(
            params=GeneratorParams(
                connection_ranges=[
                    ConnectionRange(
                        joint=j, type=ConnectionType.CONTINUOUS, from_frame=lo, to_frame=hi
                    )
                    for j in (Joint.DECK, Joint.BOTTOM)
                ]
            )
        ),
        store,
    )
    ids = {m.id for m in structure(mid, store).members}
    assert f"frame:{lo}" in ids and f"bkt:deck:{lo}" not in ids and f"floor:{lo}" not in ids
    assert f"bkt:deck:{frames[3]}" in ids


def test_deep_edits_reach_every_part(mid: str, store: ShellStore) -> None:
    """One bracket gets a longer arm, one frame drops its deck bracket, one floor gets
    another height (ADR 023)."""
    s = structure(mid, store)
    frames = sorted(m.frame for m in s.members if m.kind is MemberKind.FRAME and m.frame)
    a, b = frames[0], frames[1]
    before = {m.id: m for m in s.members}
    arm = (before[f"bkt:bottom:{a}"].arm_mm or 0) + 200
    floor_h = (before[f"floor:{a}"].web_height_mm or 0) + 300
    for member_id, changes in (
        (f"bkt:bottom:{a}", MemberOverride(arm_mm=arm, thickness_mm=12)),
        (f"frame:{b}", MemberOverride(deck_connection=ConnectionType.DIRECT)),
        (f"floor:{a}", MemberOverride(web_height_mm=floor_h)),
    ):
        apply_operation(mid, OverrideMember(member_id=member_id, changes=changes), store)
    after = {m.id: m for m in structure(mid, store).members}
    bkt = after[f"bkt:bottom:{a}"]
    assert bkt.arm_mm == arm and bkt.thickness_mm == 12
    assert set(bkt.overridden) == {"arm_mm", "thickness_mm"}
    assert bkt.area_m2 > before[f"bkt:bottom:{a}"].area_m2
    assert f"bkt:deck:{b}" not in after and f"beam:{b}" in after
    assert after[f"frame:{b}"].deck_connection is ConnectionType.DIRECT
    assert "deck_connection" in after[f"frame:{b}"].overridden
    assert f"bkt:deck:{frames[2]}" in after
    floor = after[f"floor:{a}"]
    assert floor.web_height_mm == floor_h
    assert floor.area_m2 > before[f"floor:{a}"].area_m2
