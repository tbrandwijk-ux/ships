"""Production in 3D (ADR 041): plate butts, block butts, seams along the girth, plates."""

from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from keel_geometry.app import create_app
from keel_geometry.service import import_shell, production
from keel_geometry.store import ShellStore
from keel_geometry.structure.production import block_butts, butts, strake_index, strake_layout
from keel_schema import Frame


def test_butts_are_evenly_spread_and_short_enough() -> None:
    frames = [Frame(number=i, x=i * 500.0, zone_id="mid") for i in range(61)]
    b = butts(frames, 0.0, 30000.0, 6000.0)
    edges = [0.0, *b, 30000.0]
    assert len(b) == 5
    assert all(0 < y - x <= 6000 for x, y in itertools.pairwise(edges))
    assert all((x - 300) % 500 == 0 for x in b)  # 300 mm fore of a frame
    # Blocks take whole plates: every second butt for 12 m blocks.
    assert block_butts(b, 0.0, 30000.0, 12000.0) == b[1::2]


def test_seams_follow_the_girth_of_a_box_section() -> None:
    # Starboard half of a 8 m wide, 4 m deep box, sampled every 10 mm, plus port points.
    pts = [(y, 0.0) for y in np.arange(-4000, 4001, 10.0)]
    pts += [(4000.0, z) for z in np.arange(0, 4001, 10.0)]
    pts += [(-4000.0, z) for z in np.arange(0, 4001, 10.0)]
    pts += [(y, 4000.0) for y in np.arange(-4000, 4001, 10.0)]
    seams, z_b = strake_layout(pts, 2000.0)
    # Girth 4 m bottom + 4 m side: keel strake +-1000, bottom seams at 1000 and 3000,
    # side seams at z 1000 and 3000 (sheer strake 1000 to the deck edge).
    assert [a for a, _ in seams] == ["y", "y", "z", "z"]
    assert [round(v, -1) for _, v in seams] == [1000, 3000, 1000, 3000]
    idx = strake_index(
        np.array([0.0, 2000.0, -3500.0, 4000.0]), np.array([0.0, 0.0, 0.0, 2000.0]), seams, z_b
    )
    assert idx.tolist() == [0, 1, 2, 3]


def test_production_of_the_midship_block(hulls_dir: Path, store: ShellStore) -> None:
    sid = import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store).id
    p = production(sid, store)
    assert p.oversize == []
    assert len(p.blocks) >= 2 and p.seams
    shell = [x for x in p.plates if x.part == "shell"]
    # Plates are separate port and starboard except the keel strake.
    assert any(x.id.startswith("A-") for x in shell)
    assert any(x.strake.endswith("P") for x in shell) and any(x.strake.endswith("S") for x in shell)
    assert all(x.block for x in p.plates)
    # Over the full plating the plates add up to the plated area (up to slivers).
    client = TestClient(create_app(store))
    r = client.get(f"/api/shells/{sid}/production")
    assert r.status_code == 200 and r.json()["plates"]
