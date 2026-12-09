"""Member geometry from plans, with OCCT (exact B-rep).

Recipe per planar member (ADR 007, solids in ADR 010):
1. Section the closed shell solid with the member plane -> planar face(s) bounded by the
   moulded lines of hull and deck.
2. Web: plates (bulkheads, girders) keep the whole face; rings (frames, web frames,
   longitudinals) keep a band along the boundary, from ``ring_start_mm`` to the web depth
   (2D inward offsets of the outer wire).
3. Solid: the web face is extruded along the plane normal by its thickness, on the side the
   plan says. A profile adds its flange or bulb as a second band at the top of the web,
   extruded by the flange width. In a planar member every profile part is a rectangle in
   (inward offset, normal) coordinates, so this is the profile swept along the moulded line.
4. ``x_range``/``z_max`` set: clip with a box (longitudinals per zone, bottom girders).
Shell and deck plates are the shell faces thickened by the plate thickness.

Faces are tessellated here so a worker process returns plain arrays.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
from build123d import (
    Align,
    Box,
    Compound,
    Face,
    Kind,
    Location,
    Shape,
    Solid,
    Vector,
    Wire,
    extrude,
)
from numpy.typing import NDArray
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt

from keel_geometry.slicing import TriMesh, triangulate
from keel_geometry.structure import profiles
from keel_geometry.structure.plan import MemberPlan

log = logging.getLogger("keel.structure")

_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
_BIG = 1e7
WIRE_TOLERANCE_MM = 0.5
NO_INTERSECTION = "no intersection with the shell"
# Members are many and mostly flat: coarser than the hull, relative to each member's size.
MEMBER_DEFLECTION = 1e-4
MEMBER_ANGULAR = 0.1


@dataclass(frozen=True)
class MemberGeometry:
    id: str
    area_mm2: float  # moulded area of the member face(s)
    volume_mm3: float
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


class _Offsets:
    """Inward offsets of a face's outer wire, each computed once, with their areas."""

    def __init__(self, face: Face) -> None:
        self.outer = face.outer_wire()
        self._cache: dict[float, tuple[Wire, float] | None] = {0.0: (self.outer, face.area)}
        self._polygon: Wire | None = None

    def at(self, depth: float) -> tuple[Wire, float] | None:
        depth = max(depth, 0.0)
        if depth not in self._cache:
            self._cache[depth] = self._compute(depth)
        return self._cache[depth]

    def _compute(self, depth: float) -> tuple[Wire, float] | None:
        for attempt in range(2):
            if attempt == 1 and self._polygon is None:
                self._polygon = _polygonised(self.outer)
            candidate = self.outer if attempt == 0 else self._polygon
            assert candidate is not None
            try:
                inner = candidate.offset_2d(-depth, kind=Kind.INTERSECTION)
                area = Face(inner).area
            except Exception:
                continue
            if area > 0:
                return inner, area
        return None

    def band(self, start: float, end: float) -> Face | None:
        """Band along the boundary between two inward offsets. Sections too small for a band
        (near the ends of the ship) are filled: there the member fills the section."""
        outer = self.at(start)
        if outer is None:
            return None
        inner = self.at(end)
        if inner is None or not inner[1] < outer[1]:
            return Face(outer[0])
        return Face(outer[0], [inner[0]])


def _slab(face: Face, normal: Vector, lo: float, hi: float) -> Solid:
    """The face extruded along the normal from lo to hi (mm)."""
    base = face.moved(Location(normal * lo)) if lo else face
    return extrude(base, amount=hi - lo, dir=normal)


def _interval(side: int, width: float, anchor: float = 0.0) -> tuple[float, float]:
    """Thickness interval from the moulded plane: one-sided (+1/-1) or centred (0)."""
    if side == 0:
        return anchor - width / 2, anchor + width / 2
    return (0.0, width) if side > 0 else (-width, 0.0)


@dataclass(frozen=True)
class _Layer:
    """A face in the moulded plane and the thickness interval it is extruded over."""

    face: Face
    lo: float
    hi: float
    web: bool


def _layers(face: Face, p: MemberPlan) -> list[_Layer]:
    start = p.ring_start_mm
    off = _Offsets(face)
    if p.profile is not None:
        prof = p.profile
        h, tw = prof.height_mm, prof.web_thickness_mm
        web = off.band(start, start + h)
        if web is None:
            return []
        lo, hi = _interval(p.side, tw)
        out = [_Layer(web, lo, hi, True)]
        fl = profiles.flange(prof)
        top = off.band(start + h - fl.thickness_mm, start + h) if fl else None
        if fl is not None and top is not None and top.area < web.area:
            side = 0 if fl.symmetric else p.side
            out.append(_Layer(top, *_interval(side, fl.width_mm, (lo + hi) / 2), False))
        return out
    web = face if p.ring_depth_mm is None else off.band(start, start + p.ring_depth_mm)
    if web is None:
        return []
    return [_Layer(web, *_interval(p.side, p.thickness_mm or 10.0), True)]


def _polygonised(wire: Wire, step_mm: float = 150.0) -> Wire:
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


def member_shape(solid: Shape, p: MemberPlan) -> tuple[float, Shape] | None:
    """(moulded area, member solid) or None when the plane misses the shell."""
    assert p.plane is not None
    faces = _plane_faces(solid, p.plane.axis.value, p.plane.position_mm)
    if not faces:
        return None
    normal = Vector(*_AXES[p.plane.axis.value])
    area = 0.0
    parts: list[Solid] = []
    for layer in (layer for f in faces for layer in _layers(f, p)):
        # Clip the planar face, then extrude: far cheaper than clipping solids.
        for clipped in _clip(layer.face, p.x_range, p.z_max).faces():
            if layer.web:
                area += clipped.area
            parts.append(_slab(clipped, normal, layer.lo, layer.hi))
    if not parts:
        return None
    return area, parts[0] if len(parts) == 1 else Compound(parts)


def build(solid: Shape, p: MemberPlan) -> MemberGeometry:
    try:
        result = member_shape(solid, p)
    except Exception as exc:  # OCCT failures: report per member, keep going
        log.warning("member %s failed: %s", p.id, exc)
        return MemberGeometry(p.id, 0.0, 0.0, _empty(), error=str(exc) or type(exc).__name__)
    if result is None:
        return MemberGeometry(p.id, 0.0, 0.0, _empty(), error=NO_INTERSECTION)
    area, shape = result
    return MemberGeometry(
        p.id, area, shape.volume, triangulate(shape, MEMBER_DEFLECTION, MEMBER_ANGULAR)
    )


def thicken_faces(faces: list[Face], member_id: str, thickness: float) -> MemberGeometry:
    """Plates from shell faces: each face thickened along its normal (outward for a solid's
    faces when thickness > 0). Faces OCCT can't offset stay as surfaces."""
    parts: list[Shape] = []
    failed = 0
    for f in faces:
        try:
            parts.append(Solid.thicken(f, thickness))
        except Exception:
            failed += 1
            parts.append(f)
    if failed:
        log.info("%s: %d of %d faces could not be thickened", member_id, failed, len(faces))
    compound = Compound(parts)
    volume = sum(s.volume for s in compound.solids())
    return MemberGeometry(
        member_id,
        sum(f.area for f in faces),
        volume,
        triangulate(compound, MEMBER_DEFLECTION, MEMBER_ANGULAR),
    )


def _empty() -> TriMesh:
    z: NDArray[np.float64] = np.zeros((0, 3))
    return TriMesh(z, np.zeros((0, 3), np.int64))
