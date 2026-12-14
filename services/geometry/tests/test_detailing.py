"""Detailing (ADR 040): slots for longitudinals, drain holes and weld scallops."""

from __future__ import annotations

from pathlib import Path

import pytest
from keel_geometry.service import apply_operation, import_shell, structure
from keel_geometry.store import ShellStore
from keel_geometry.structure.detail import _drain_positions
from keel_schema import MemberKind, SetGeneratorParams, StructuralSystem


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
