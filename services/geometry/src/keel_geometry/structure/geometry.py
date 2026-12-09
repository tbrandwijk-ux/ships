"""Member geometry from plans, with OCCT (exact B-rep).

Recipe per planar member (ADR 007):
1. Section the closed shell solid with the member plane -> planar face(s) bounded by the
   molded lines of hull and deck.
2. ``ring_depth_mm`` set: keep a ring of that depth along the boundary (2D inward offset of
   the outer wire, used as a hole). That is a frame/web/longitudinal web in its plane.
3. ``x_range``/``z_max`` set: clip with a box (longitudinals per zone, bottom girders).
Shell and deck plates are the shell faces themselves.

Faces are tessellated here so a worker process returns plain arrays.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
from build123d import Align, Box, Compound, Face, Kind, Location, Shape, Wire
from numpy.typing import NDArray
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt

from keel_geometry.slicing import TriMesh, triangulate
from keel_geometry.structure.plan import MemberPlan

log = logging.getLogger("keel.structure")

_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
_BIG = 1e7
WIRE_TOLERANCE_MM = 0.5
NO_INTERSECTION = "no intersection with the shell"


@dataclass(frozen=True)
class MemberGeometry:
    id: str
    area_mm2: float
    mesh: TriMesh
    error: str | None = None


def _plane_faces(solid: Shape, axis: str, position: float) -> list[Face]:
    n = _AXES[axis]
    origin = tuple(position * c for c in n)
    sec = BRepAlgoAPI_Section(solid.wrapped, gp_Pln(gp_Pnt(*origin), gp_Dir(*n)), False)
    sec.Approximation(True)
    sec.ComputePCurveOn1(False)
    sec.Build()
    edges = Compound(sec.Shape()).edges()
    if not edges:
        return []
    # Section edges of approximated B-spline surfaces can leave sub-mm gaps.
    wires = [w for w in Wire.combine(edges, tol=WIRE_TOLERANCE_MM) if w.is_closed]
    if not wires:
        return []
    # Nested wires (e.g. a section through a hull with an opening) become holes.
    wires.sort(key=lambda w: Face(w).area, reverse=True)
    faces: list[Face] = []
    for w in wires:
        face = Face(w)
        parent = next((f for f in faces if f.is_inside(w.center())), None)
        if parent is None:
            faces.append(face)
        else:
            idx = faces.index(parent)
            faces[idx] = Face(parent.outer_wire(), [*parent.inner_wires(), w])
    return faces


def _ring(face: Face, depth: float) -> Face:
    """Band of the given depth along the boundary. Sections too small for a ring (near the
    ends of the ship) are kept whole: there the member fills the section."""
    outer = face.outer_wire()
    for candidate in (outer, _polygonised(outer)):
        try:
            inner = candidate.offset_2d(-depth, kind=Kind.INTERSECTION)
            inner_area = Face(inner).area
        except Exception:
            continue
        if 0 < inner_area < face.area:
            return Face(outer, [inner])
    return face


def _polygonised(wire: Wire, step_mm: float = 50.0) -> Wire:
    """Polygon through the wire. OCCT's 2D offset of B-spline sections fails in roughly a
    quarter of the cases on curved hulls; offsetting a fine polygon almost never does."""
    pts = []
    for e in wire.order_edges():
        n = max(4, int(e.length / step_mm))
        pts += [e.position_at(i / n) for i in range(n)]
    return Wire.make_polygon(pts, close=True)


def _clip(shape: Shape, x_range: tuple[float, float] | None, z_max: float | None) -> Shape:
    if x_range is None and z_max is None:
        return shape
    x0, x1 = x_range or (-_BIG, _BIG)
    z1 = z_max if z_max is not None else _BIG
    box = Location((x0, -_BIG, -_BIG)) * Box(
        x1 - x0, 2 * _BIG, z1 + _BIG, align=(Align.MIN, Align.MIN, Align.MIN)
    )
    return shape & box


def member_shape(solid: Shape, p: MemberPlan) -> Shape | None:
    assert p.plane is not None
    faces = _plane_faces(solid, p.plane.axis.value, p.plane.position_mm)
    if not faces:
        return None
    if p.ring_depth_mm is not None:
        faces = [_ring(f, p.ring_depth_mm) for f in faces]
    shape: Shape = faces[0] if len(faces) == 1 else Compound(faces)
    shape = _clip(shape, p.x_range, p.z_max)
    return shape if shape.faces() else None


def build(solid: Shape, p: MemberPlan) -> MemberGeometry:
    try:
        shape = member_shape(solid, p)
    except Exception as exc:  # OCCT failures: report per member, keep going
        log.warning("member %s failed: %s", p.id, exc)
        return MemberGeometry(p.id, 0.0, _empty(), error=str(exc) or type(exc).__name__)
    if shape is None:
        return MemberGeometry(p.id, 0.0, _empty(), error=NO_INTERSECTION)
    return MemberGeometry(p.id, sum(f.area for f in shape.faces()), triangulate(shape))


def build_faces(solid: Shape, faces: list[Face], member_id: str) -> MemberGeometry:
    compound = Compound(faces)
    return MemberGeometry(member_id, sum(f.area for f in faces), triangulate(compound))


def _empty() -> TriMesh:
    z: NDArray[np.float64] = np.zeros((0, 3))
    return TriMesh(z, np.zeros((0, 3), np.int64))
