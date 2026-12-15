"""Members are real solids: plates with thickness on the right side, profiles with their
web and bulb/flange, shell plating thickened off the moulded surface (ADR 010)."""

import json
import struct
from pathlib import Path

import numpy as np
import pytest
from keel_geometry import grid as gridlib
from keel_geometry.analysis import bounding_box
from keel_geometry.service import MESH_VERSION, ensure_meshes, import_shell
from keel_geometry.slicing import TriMesh
from keel_geometry.store import ShellStore
from keel_geometry.structure import geometry, profiles
from keel_geometry.structure import plan as planner
from keel_geometry.structure.generate import _plate_faces, as_solid
from keel_geometry.structure.glb import Node, write_glb
from keel_geometry.testhulls.midship import midship_block
from keel_schema import GeneratorParams, MemberKind, PlatingSide


@pytest.fixture(scope="module")
def midship():  # type: ignore[no-untyped-def]
    solid = as_solid(midship_block())
    assert solid is not None
    bbox = bounding_box(solid)
    grid = gridlib.default_grid(bbox)
    resolved = planner.resolve(GeneratorParams(), bbox, grid)
    plans = planner.orient(planner.plan(resolved, bbox, grid), resolved, bbox, grid)
    return solid, bbox, resolved, plans, grid


def _first(plans: list[planner.MemberPlan], kind: MemberKind) -> planner.MemberPlan:
    return next(p for p in plans if p.kind is kind)


def test_bulkhead_is_a_plate_towards_the_keerspant(midship) -> None:  # type: ignore[no-untyped-def]
    solid, _, resolved, plans, grid = midship
    x_turn = gridlib.frame_x(grid.frames, resolved.turning_frame)
    for p in (p for p in plans if p.kind is MemberKind.BULKHEAD):
        assert p.plane is not None and p.thickness_mm is not None
        result = geometry.member_shape(solid, p)
        assert result is not None
        area, shape, _ = result
        assert shape.volume == pytest.approx(area * p.thickness_mm, rel=1e-6)
        bb = shape.bounding_box()
        x = p.plane.position_mm
        if abs(x - x_turn) < 1:
            assert p.side == 0
        elif x < x_turn:
            assert pytest.approx((x, x + p.thickness_mm), abs=1e-3) == (bb.min.X, bb.max.X)
        else:
            assert pytest.approx((x - p.thickness_mm, x), abs=1e-3) == (bb.min.X, bb.max.X)


def test_frame_has_web_and_bulb(midship) -> None:  # type: ignore[no-untyped-def]
    solid, _, resolved, plans, grid = midship
    x_turn = gridlib.frame_x(grid.frames, resolved.turning_frame)
    # A frame fore of the keerspant: web and bulb towards aft (the keerspant).
    p = next(
        p
        for p in plans
        if p.kind is MemberKind.FRAME and p.plane is not None and p.plane.position_mm > x_turn
    )
    assert p.side == -1
    assert p.profile is not None and p.profile.type is profiles.ProfileType.HP
    fl = profiles.flange(p.profile)
    assert fl is not None
    result = geometry.member_shape(solid, p)
    assert result is not None
    area, shape, _ = result
    h, tw = p.profile.height_mm, p.profile.web_thickness_mm
    # Web: a band of depth h along the girth. Bulb: a band of depth tf at the web's top,
    # extruded over the bulb width. Bands scale with depth up to corner effects (~1 %).
    expected = area * tw + area * fl.thickness_mm / h * fl.width_mm
    assert shape.volume == pytest.approx(expected, rel=0.02)
    assert len(shape.solids()) == 2
    # Everything lies at x <= the moulded plane.
    assert p.plane is not None
    assert pytest.approx(p.plane.position_mm, abs=1e-3) == shape.bounding_box().max.X
    assert pytest.approx(p.plane.position_mm - fl.width_mm, abs=1e-3) == shape.bounding_box().min.X


def test_plating_inside_moves_webs_in(midship) -> None:  # type: ignore[no-untyped-def]
    solid, bbox, resolved, plans, grid = midship
    # Default (client practice): the model is the outer side of the plating.
    assert resolved.plating_side is PlatingSide.INSIDE
    outside = resolved.model_copy(update={"plating_side": PlatingSide.OUTSIDE})
    p_in = _first(plans, MemberKind.FRAME)
    p_out = _first(planner.orient(plans, outside, bbox, grid), MemberKind.FRAME)
    assert p_in.ring_start_mm == resolved.shell_thickness_mm
    assert p_out.ring_start_mm == 0
    a_out = geometry.member_shape(solid, p_out)
    a_in = geometry.member_shape(solid, p_in)
    assert a_out is not None and a_in is not None
    assert a_in[0] < a_out[0]  # same depth, shorter girth further in


def test_centre_girder_is_centred(midship) -> None:  # type: ignore[no-untyped-def]
    solid, _, _, plans, _ = midship
    p = next(p for p in plans if p.id == "girder:0")
    assert p.side == 0 and p.thickness_mm is not None
    result = geometry.member_shape(solid, p)
    assert result is not None
    bb = result[1].bounding_box()
    assert pytest.approx((-p.thickness_mm / 2, p.thickness_mm / 2)) == (bb.min.Y, bb.max.Y)


def test_shell_plating_thickened_off_the_surface(midship) -> None:  # type: ignore[no-untyped-def]
    solid, bbox, _, _, _ = midship
    faces = _plate_faces(solid, None)  # type: ignore[arg-type]
    hull = faces[next(iter(faces))]
    g = geometry.thicken_faces(hull, "plate:hull", 10.0)
    assert g.volume_mm3 == pytest.approx(g.area_mm2 * 10.0, rel=0.01)
    v = g.mesh.vertices
    assert v[:, 2].min() == pytest.approx(bbox.min.z - 10.0, abs=1e-3)  # outward: below
    g_in = geometry.thicken_faces(hull, "plate:hull", -10.0)  # inward (the default side)
    assert g_in.mesh.vertices[:, 2].min() == pytest.approx(bbox.min.z, abs=1e-3)


def test_glb_has_vertex_normals() -> None:
    mesh = TriMesh(
        np.array([[0, 0, 0], [1000, 0, 0], [0, 1000, 0]], float), np.array([[0, 1, 2]], np.int64)
    )
    glb = write_glb([Node("a", mesh, 0, {"id": "a"})], [("m", (1, 1, 1, 1))])
    n = struct.unpack("<I", glb[12:16])[0]
    doc = json.loads(glb[20 : 20 + n])
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]
    assert set(attrs) == {"POSITION", "NORMAL"}


def test_old_meshes_are_rebuilt(hulls_dir: Path, store: ShellStore) -> None:
    shell = import_shell((hulls_dir / "midship.step").read_bytes(), "midship.step", store)
    marker = store.dir_for(shell.id) / "mesh.version"
    assert marker.read_text() == MESH_VERSION
    marker.write_text("1")
    store.mesh_path(shell.id).write_bytes(b"stale")
    current = ensure_meshes(shell.id, store)
    assert marker.read_text() == MESH_VERSION
    assert store.mesh_path(shell.id).read_bytes()[:4] == b"glTF"
    assert current.mesh_url.endswith(f"?v={MESH_VERSION}")


def test_keerspant_defaults_to_the_widest_section(hulls_dir: Path, store: ShellStore) -> None:
    from keel_geometry.service import structure, vessel_state

    shell = import_shell((hulls_dir / "yacht20.step").read_bytes(), "yacht20.step", store)
    s = structure(shell.id, store)
    turning = s.resolved.turning_frame
    assert turning is not None
    x_turn = gridlib.frame_x(vessel_state(shell.id, store).grid.frames, turning)
    mesh = TriMesh.load(str(store.trimesh_path(shell.id)))
    half = [
        max(abs(v[1]) for v in mesh.vertices[np.abs(mesh.vertices[:, 0] - x) < 300])
        for x in (x_turn - 2000, x_turn, x_turn + 2000)
    ]
    assert half[1] >= half[0] and half[1] >= half[2]  # widest around the keerspant


def test_keerspant_can_be_set(midship) -> None:  # type: ignore[no-untyped-def]
    _, bbox, resolved, plans, grid = midship
    first = gridlib.frames(grid.frames)[2].number
    p2 = resolved.model_copy(update={"turning_frame": first})
    out = planner.orient(plans, p2, bbox, grid)
    x_turn = gridlib.frame_x(grid.frames, first)
    for p in out:
        if p.plane is not None and p.plane.axis.value == "x":
            pos = p.plane.position_mm
            expected = 0 if abs(pos - x_turn) < 1 else (1 if pos < x_turn else -1)
            assert p.side == expected, p.id
