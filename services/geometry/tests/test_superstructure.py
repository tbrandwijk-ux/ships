"""Basic input and superstructure (iteration 8, ADR 015) on the superyacht test hull."""

from collections import Counter
from pathlib import Path

import pytest
from keel_geometry.service import import_shell, structure
from keel_geometry.store import ShellStore
from keel_geometry.structure import superstructure
from keel_geometry.testhulls.superyacht import MAIN_HOUSE, UPPER_HOUSE
from keel_schema import BodyKind, Material, MemberKind, ReferenceKind, Structure

HULLS = Path(__file__).parents[3] / "testdata" / "hulls"


@pytest.fixture(scope="module")
def yacht(tmp_path_factory: pytest.TempPathFactory) -> Structure:
    store = ShellStore(tmp_path_factory.mktemp("data"))
    shell = import_shell((HULLS / "superyacht.step").read_bytes(), "superyacht.step", store)
    return structure(shell.id, store)


def test_bodies_recognised(yacht: Structure) -> None:
    kinds = [(b.id, b.kind, b.label) for b in yacht.bodies]
    assert kinds == [
        ("hull", BodyKind.HULL, "hull"),
        ("house1", BodyKind.DECKHOUSE, "deckhouse_main"),
        ("house2", BodyKind.DECKHOUSE, "deckhouse_upper"),
    ]
    # ASSUMPTION (ADR 015): deckhouses in the hull material unless set.
    assert {b.material for b in yacht.bodies} == {Material.STEEL}


def test_reference_planes(yacht: Structure) -> None:
    refs = {r.id: r for r in yacht.references}
    assert refs["baseline"].z_mm == pytest.approx(0, abs=20)
    assert refs["tank_top"].kind is ReferenceKind.TANK_TOP
    assert refs["baseline"].z_mm < refs["tank_top"].z_mm < refs["main_deck"].z_mm
    assert refs["house1:deck"].z_mm == pytest.approx(MAIN_HOUSE.z_top, abs=1)
    assert refs["house2:deck"].z_mm == pytest.approx(UPPER_HOUSE.z_top, abs=1)
    # The upper house stands on the deck of the main house: no separate floor plane.
    assert "house2:floor" not in refs


def test_deckhouse_members(yacht: Structure) -> None:
    houses = [m for m in yacht.members if m.body in ("house1", "house2")]
    count = Counter((m.body, m.kind) for m in houses)
    for body in ("house1", "house2"):
        assert count[(body, MemberKind.DECK_PLATE)] == 1
        assert count[(body, MemberKind.WALL_PLATE)] == 1
        assert count[(body, MemberKind.DECK_BEAM)] > 10
        assert count[(body, MemberKind.STIFFENER)] > 10
    # Real solids, not display-only surfaces.
    assert all((m.volume_m3 or 0) > 0 for m in houses)
    assert not [i for i in yacht.issues if i.code == "members_skipped"]
    # Hull members are tagged with their body too.
    assert all(m.body == "hull" for m in yacht.members if m.kind is MemberKind.FRAME)


def test_house_faces_leave_out_the_floor() -> None:
    from build123d import Box

    decks, walls = superstructure.house_faces(Box(4000, 2000, 2500).solid())
    assert len(decks) == 1 and len(walls) == 4  # bottom face is the deck below


def test_aluminium_superstructure_scantlings(yacht: Structure) -> None:
    body = yacht.bodies[1].model_copy(update={"material": Material.ALUMINIUM})
    steel = superstructure.scantlings(yacht.resolved, yacht.bodies[1])
    alu = superstructure.scantlings(yacht.resolved, body)
    assert alu.plate_mm > steel.plate_mm
    assert alu.beam.type.value == "FB" and steel.beam.type.value == "HP"
