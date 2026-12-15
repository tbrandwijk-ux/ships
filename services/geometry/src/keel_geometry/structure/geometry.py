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
4. ``x_range``/``y_range``/``z_min``/``z_max`` set: clip with a box (longitudinals per zone,
   bottom girders, bounded hand-placed members).
Shell and deck plates are the shell faces thickened by the plate thickness.

Faces are tessellated here so a worker process returns plain arrays.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import numpy as np
from build123d import (
    Align,
    BoundBox,
    Box,
    Compound,
    Face,
    Kind,
    Location,
    Plane,
    Shape,
    Solid,
    Vector,
    Wire,
    extrude,
)
from keel_schema import MemberKind
from numpy.typing import NDArray
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.GeomAbs import GeomAbs_C2
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_ShapeDivideContinuity

from keel_geometry.slicing import TriMesh, triangulate
from keel_geometry.structure import profiles
from keel_geometry.structure.plan import MemberPlan

log = logging.getLogger("keel.structure")

_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
_BIG = 1e7
WIRE_TOLERANCE_MM = 0.5
NO_INTERSECTION = "no intersection with the shell"
# Members are many and mostly flat: coarser than the hull, relative to each member's size.
MEMBER_DEFLECTION = 3e-4
MEMBER_ANGULAR = 0.15


@dataclass(frozen=True)
class MemberGeometry:
    id: str
    area_mm2: float  # moulded area of the member face(s)
    volume_mm3: float
    mesh: TriMesh
    error: str | None = None
    mesh_only: int = 0  # face pieces that are display meshes, not solids
    # Details in the member (ADR 042): (kind, x, y, z) for symbols in the client.
    marks: tuple[tuple[str, float, float, float], ...] = ()


# Per process: the last sections and their offsets, so the parts of one frame (side, beam,
# floor, brackets; ADR 022) section the hull once.
_SECTIONS: dict[tuple[int, str, float], list[Face]] = {}
_OFFSETS: dict[tuple[int, int], _Offsets] = {}


def _sections(solid: Shape, axis: str, position: float) -> list[Face]:
    key = (id(solid), axis, round(position, 3))
    if key not in _SECTIONS:
        if len(_SECTIONS) > 32:
            _SECTIONS.clear()
            _OFFSETS.clear()
        _SECTIONS[key] = _plane_faces(solid, axis, position)
    return _SECTIONS[key]


def _offsets(face: Face) -> _Offsets:
    key = (id(face), 0)
    if key not in _OFFSETS:
        _OFFSETS[key] = _Offsets(face)
    return _OFFSETS[key]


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
    # Degenerate wires (e.g. a tangent touch at a deckhouse) don't make a face: drop them.
    made: list[tuple[Wire, Face]] = []
    for w in wires:
        try:
            made.append((w, Face(w)))
        except Exception:
            log.debug("dropped a section wire that makes no face")
    made.sort(key=lambda wf: wf[1].area, reverse=True)
    faces: list[Face] = []
    for w, face in made:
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
        self.points: list[tuple[float, float]] | None = None  # see _outline

    def at(self, depth: float) -> tuple[Wire, float] | None:
        depth = max(depth, 0.0)
        if depth not in self._cache:
            self._cache[depth] = self._compute(depth)
        return self._cache[depth]

    def _compute(self, depth: float) -> tuple[Wire, float] | None:
        # Polygon first: offsetting a 150 mm polygon is ~5x faster than offsetting the exact
        # B-spline section, and the B-spline offset fails on roughly a quarter of curved
        # sections anyway. The exact wire is the fallback.
        if self._polygon is None:
            self._polygon = _polygonised(self.outer)
        for candidate in (self._polygon, self.outer):
            try:
                inner = candidate.offset_2d(-depth, kind=Kind.INTERSECTION)
                area = Face(inner).area
            except Exception:
                continue
            if area > 0:
                return inner, area
        return None

    def rounded(self, depth: float, radius: float) -> Wire | None:
        """Inner boundary at ``depth`` whose corners have at least ``radius`` (a
        morphological opening: shrink by depth + radius, grow back by radius with arcs)."""
        shrunk = self.at(depth + radius)
        if shrunk is None:
            return None
        try:
            out = shrunk[0].offset_2d(radius, kind=Kind.ARC)
            return out if Face(out).area > 0 else None
        except Exception:
            return None

    def band(self, start: float, end: float, radius: float | None = None) -> Face | None:
        """Band from ``start`` to ``end``; ``radius`` rounds the inner (free) edge's corners."""
        if radius:
            outer = self.at(start)
            inner_wire = self.rounded(end, radius)
            if outer is not None and inner_wire is not None:
                try:
                    if Face(inner_wire).area < outer[1]:
                        return Face(outer[0], [inner_wire])
                except Exception:
                    pass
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
    off = _offsets(face)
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
    web = (
        face
        if p.ring_depth_mm is None
        else off.band(start, start + p.ring_depth_mm, p.corner_radius_mm)
    )
    if web is None:
        return []
    lo, hi = _interval(p.side, p.thickness_mm or 10.0)
    out = [_Layer(web, lo, hi, True)]
    if p.ring_depth_mm is not None and p.fill_below_z is not None:
        # Aluminium style (ADR 044): the ring is a full floor plate below the tank top.
        bb = face.bounding_box()
        below = face & _box(bb.min.X - 1, bb.max.X + 1, -_BIG, _BIG, -_BIG, p.fill_below_z)
        try:
            fused = web.fuse(*below.faces()).clean() if below.faces() else web
            merged = list(fused.faces())
        except Exception:
            merged = [web, *below.faces()]
        out = [_Layer(f, lo, hi, True) for f in merged]
    if p.ring_depth_mm is not None and p.flange is not None:
        fl = _face_plate(off, start + p.ring_depth_mm, p.flange[1], p.corner_radius_mm)
        if fl is not None:
            if p.flange_above_z is not None:
                bb = fl.bounding_box()
                fl_faces = list(
                    (
                        fl & _box(bb.min.X - 1, bb.max.X + 1, -_BIG, _BIG, p.flange_above_z, _BIG)
                    ).faces()
                )
            else:
                fl_faces = [fl]
            out += [_Layer(f, *_interval(0, p.flange[0], (lo + hi) / 2), False) for f in fl_faces]
    return out


def _face_plate(off: _Offsets, end: float, t: float, radius: float | None) -> Face | None:
    """Strip of thickness t (in the plane) just inside a ring's free edge at depth ``end``:
    the face plate, extruded across the web by its width (ADR 044)."""
    try:
        if radius:
            inner = off.rounded(end, radius)
        else:
            at = off.at(end)
            inner = at[0] if at is not None else None
        if inner is None:
            return None
        outer = inner.offset_2d(t, kind=Kind.ARC)
        return Face(outer, [inner])
    except Exception:
        log.debug("face plate failed")
        return None


def _polygonised(wire: Wire, step_mm: float = 150.0) -> Wire:
    """Polygon through the wire (sag < 2 mm at R = 2 m). Offsetting it almost never fails."""
    pts = []
    for e in wire.order_edges():
        n = max(4, int(e.length / step_mm))
        pts += [e.position_at(i / n) for i in range(n)]
    return Wire.make_polygon(pts, close=True)


def _clip(shape: Shape, p: MemberPlan) -> Shape:
    """Cut a planar face to the member's bounds: x range, y range, z range."""
    if p.x_range is None and p.z_max is None and p.y_range is None and p.z_min is None:
        return shape
    x0, x1 = p.x_range or (-_BIG, _BIG)
    y0, y1 = p.y_range or (-_BIG, _BIG)
    z0 = p.z_min if p.z_min is not None else -_BIG
    z1 = p.z_max if p.z_max is not None else _BIG
    if x1 <= x0 or y1 <= y0 or z1 <= z0:
        return Compound([])
    box = Location((x0, y0, z0)) * Box(
        x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN, Align.MIN, Align.MIN)
    )
    return shape & box


def _cut(shape: Shape, p: MemberPlan) -> Shape:
    """Cut the boxes of crossing hand-placed plates out of a planar face (trim.py)."""
    if not p.cuts:
        return shape
    bb = shape.bounding_box()
    for x0, x1, y0, y1, z0, z1 in p.cuts:
        x0, x1 = max(x0, bb.min.X - 1), min(x1, bb.max.X + 1)
        y0, y1 = max(y0, bb.min.Y - 1), min(y1, bb.max.Y + 1)
        z0, z1 = max(z0, bb.min.Z - 1), min(z1, bb.max.Z + 1)
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            continue
        shape = shape - Location((x0, y0, z0)) * Box(
            x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN, Align.MIN, Align.MIN)
        )
    return shape


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Shape:
    return Location((x0, y0, z0)) * Box(
        x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN, Align.MIN, Align.MIN)
    )


def _zband(shape: Shape, z0: float, z1: float) -> list[Face]:
    """The faces of a planar (x = const) shape between two heights."""
    if z1 <= z0:
        return []
    bb = shape.bounding_box()
    return list((shape & _box(bb.min.X - 1, bb.max.X + 1, -_BIG, _BIG, z0, z1)).faces())


def _half_breadth(region: Face, z: float, sign: int) -> float | None:
    """Outermost |y| of a planar region at height z on one side (None: nothing there)."""
    bb = region.bounding_box()
    y0, y1 = (0.0, _BIG) if sign > 0 else (-_BIG, 0.0)
    cut = region & _box(bb.min.X - 1, bb.max.X + 1, y0, y1, z - 2, z + 2)
    if not cut.faces():
        return None
    cb = cut.bounding_box()
    return float(cb.max.Y) if sign > 0 else float(-cb.min.Y)


def _polygon(x: float, pts: list[tuple[float, float]]) -> Face:
    return Face(Wire.make_polygon([Vector(x, y, z) for y, z in pts], close=True))


def _connection_layers(face: Face, p: MemberPlan) -> list[_Layer]:
    """Parts of a split frame ring (ADR 022, connections.py), in the moulded plane."""
    h = p.ring_depth_mm or 100.0
    x = face.center().X
    bb = face.bounding_box()
    # Deck height at the ship's side: highest point of the section outboard of 85 % beam.
    side_cut = face & _box(x - 1, x + 1, 0.85 * bb.max.Y, _BIG, -_BIG, _BIG)
    z_side = side_cut.bounding_box().max.Z if side_cut.faces() else bb.max.Z
    z_beam = z_side - p.ring_start_mm - h  # underside of the deck beam at the side
    z_floor = p.floor_top_z if p.floor_top_z is not None else bb.min.Z
    z_lo = z_floor if p.split_bottom else -_BIG
    z_hi = z_beam if p.split_deck else _BIG
    t = p.thickness_mm or 10.0

    if p.part in ("side", "beam"):
        lo_z, hi_z = (z_lo, z_hi) if p.part == "side" else (z_beam, _BIG)
        return [
            _Layer(f, layer.lo, layer.hi, layer.web)
            for layer in _layers(face, p)
            for f in _zband(layer.face, lo_z, hi_z)
        ]
    if p.part == "floor":
        lo, hi = _interval(p.side, t)
        return [_Layer(f, lo, hi, True) for f in _zband(face, -_BIG, z_floor)]

    # Brackets: the corner between two members, cut off by a straight free edge, inside the
    # ring's inner boundary (so the bracket meets both members' inner edges).
    inner = _offsets(face).at(p.ring_start_mm + h)
    if inner is None or p.arm_mm is None:
        return []
    region = Face(inner[0])
    a = p.arm_mm
    lo, hi = _interval(p.side, t)
    out: list[_Layer] = []
    for sign in (1, -1):
        if p.part == "bracket_deck":
            yc, yb = (
                _half_breadth(region, z_beam - 5, sign),
                _half_breadth(region, z_beam - a, sign),
            )
            if yc is None or yb is None:
                continue
            pts = [
                (yb, z_beam - a),
                (yc - a, z_beam),
                (yc - a, z_beam + h + 200),
                (yb + 2000, z_beam + h + 200),
                (yb + 2000, z_beam - a),
            ]
        else:
            yc, yb = (
                _half_breadth(region, z_floor + 5, sign),
                _half_breadth(region, z_floor + a, sign),
            )
            if yc is None or yb is None:
                continue
            pts = [
                (yc - a, z_floor),
                (yb, z_floor + a),
                (yb + 2000, z_floor + a),
                (yb + 2000, z_floor),
            ]
        q = _polygon(x, [(sign * y, z) for y, z in pts])
        out += [_Layer(f, lo, hi, True) for f in (region & q).faces()]
    return out


_AXIS_INDEX = {"x": 0, "y": 1, "z": 2}
SNIPE_MARGIN_MM = 60.0  # the snipe cut reaches past the web top, through the flange


def _end_planes(p: MemberPlan, face: Face) -> list[tuple[str, float, int]]:
    """Free ends of a stiffener as (axis, coordinate, direction into the member). ``face``
    is the whole section the member lies in."""
    out: list[tuple[str, float, int]] = []
    if p.x_range is not None:
        out += [("x", p.x_range[0], 1), ("x", p.x_range[1], -1)]
    if p.part in ("side", "beam") and p.ring_depth_mm is not None:
        h = p.ring_depth_mm
        bb = face.bounding_box()
        x = face.center().X
        side_cut = face & _box(x - 1, x + 1, 0.85 * bb.max.Y, _BIG, -_BIG, _BIG)
        z_side = side_cut.bounding_box().max.Z if side_cut.faces() else bb.max.Z
        z_beam = z_side - p.ring_start_mm - h
        if p.part == "side":
            if p.split_bottom and p.floor_top_z is not None:
                out.append(("z", p.floor_top_z, 1))
            if p.split_deck:
                out.append(("z", z_beam, -1))
        else:
            out.append(("z", z_beam, 1))
    return out


def _snipes(web: Face, p: MemberPlan, section: Face) -> list[Face]:
    """Triangles to cut off a stiffener web at its free ends (ADR 026): from the toe
    (``snipe_toe_mm`` off the shell) at the end, at ``snipe_angle_deg`` to the shell, up
    through the web top and the flange."""
    angle = p.snipe_angle_deg
    if not angle or p.ring_depth_mm is None:
        return []
    toe = p.snipe_toe_mm if p.snipe_toe_mm is not None else 15.0
    h = p.ring_depth_mm
    run = (h + SNIPE_MARGIN_MM - toe) / math.tan(math.radians(angle))
    out: list[Face] = []
    outer = section.outer_wire()
    for axis, c, direction in _end_planes(p, section):
        i = _AXIS_INDEX[axis]
        # The web's end edges on this plane; edges sharing a vertex are one web piece.
        groups: list[list[Vector]] = []
        for e in web.edges():
            ends = [e.position_at(0), e.position_at(1)]
            if not all(abs((v.X, v.Y, v.Z)[i] - c) < 0.5 for v in ends):
                continue
            for g in groups:
                if any((u - v).length < 0.5 for u in g for v in ends):
                    g.extend(ends)
                    break
            else:
                groups.append(ends)
        along = Vector(*[direction if k == i else 0.0 for k in range(3)])
        for g in groups:
            g.sort(key=lambda v: outer.distance_to(v))
            shell, top = g[0], g[-1]
            if (top - shell).length < 1:
                continue
            n = (top - shell).normalized()
            a = shell + n * toe
            b = shell + n * (h + SNIPE_MARGIN_MM)
            out.append(
                Face(Wire.make_polygon([a - along * 5, b - along * 5, b + along * run], close=True))
            )
    return out


def _outline(face: Face) -> list[tuple[float, float]]:
    """(y, z) points along a transverse face's outer wire, every 50 mm, cached per face."""
    off = _offsets(face)
    if off.points is None:
        pts: list[tuple[float, float]] = []
        for e in off.outer.order_edges():
            n = max(4, int(e.length / 50.0))
            for i in range(n):
                v = e.position_at(i / n)
                pts.append((v.Y, v.Z))
        off.points = pts
    return off.points


def _shell_z(points: list[tuple[float, float]], y: float) -> float | None:
    """Lowest z where the outline crosses y (the bottom shell under a floor)."""
    best: float | None = None
    for (y0, z0), (y1, z1) in zip(points, points[1:] + points[:1], strict=True):
        if (y0 - y) * (y1 - y) > 0 or y0 == y1:
            continue
        z = z0 + (z1 - z0) * (y - y0) / (y1 - y0)
        best = z if best is None else min(best, z)
    return best


# Collar overlap onto the bulkhead (ADR 043): IACS CSR Pt 1 Ch 12 Sec 3 4.1.3, "for lugs
# and collars ... the overlap should be at least three times the lug thickness, need not be
# greater than 50 mm".
COLLAR_LAP_FACTOR = 3.0
COLLAR_LAP_MAX_MM = 50.0


def collar_lap(thickness_mm: float, lap_mm: float | None = None) -> float:
    """Overlap of a collar plate of this thickness: the set value, else min(3 t, 50 mm)."""
    if lap_mm:
        return lap_mm
    return min(COLLAR_LAP_FACTOR * thickness_mm, COLLAR_LAP_MAX_MM)


Mark = tuple[str, float, float, float]


@dataclass
class _Details:
    cutouts: list[Face]
    collars: list[Face]
    marks: list[Mark]


def _plane_rect(
    axis: str, pos: float, u0: float, u1: float, v0: float, v1: float, r: float = 0.0
) -> Face:
    """A rectangle with corner radius r in an axis plane, (u, v) as in Cutout (ADR 042)."""
    r = max(0.0, min(r, (u1 - u0) / 2, (v1 - v0) / 2))
    pts: list[tuple[float, float]] = []
    if r < 0.5:
        pts = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    else:
        n = 6
        for cu, cv, a0 in (
            (u1 - r, v0 + r, -90),
            (u1 - r, v1 - r, 0),
            (u0 + r, v1 - r, 90),
            (u0 + r, v0 + r, 180),
        ):
            for k in range(n + 1):
                a = math.radians(a0 + 90 * k / n)
                pts.append((cu + r * math.cos(a), cv + r * math.sin(a)))

    def at(u: float, v: float) -> Vector:
        if axis == "x":
            return Vector(pos, u, v)
        if axis == "y":
            return Vector(u, pos, v)
        return Vector(u, v, pos)

    return Face(Wire.make_polygon([at(u, v) for u, v in pts], close=True))


def _details(face: Face, p: MemberPlan) -> _Details:
    """What to cut out of a planar member and what to add (ADR 040, ADR 042): slots, drain
    holes and scallops of the detailing pass, collar plates and hand cut-outs."""
    out = _Details([], [], [])
    assert p.plane is not None
    axis, pos = p.plane.axis.value, p.plane.position_mm
    x = face.center().X
    if p.slots:
        off = _offsets(face)
        for s_axis, c, hw, depth, z_lo, z_hi in p.slots:
            band = off.band(0.0, depth)
            if band is None:
                continue
            box = (
                _box(x - 1, x + 1, c - hw, c + hw, z_lo, z_hi)
                if s_axis == "y"
                else _box(x - 1, x + 1, -_BIG, _BIG, c - hw, c + hw)
            )
            try:
                slot = (band & box).faces()
            except Exception:
                log.debug("slot %s %s failed in %s", s_axis, c, p.id)
                continue
            out.cutouts += slot
            for f in slot:
                bb = f.bounding_box()
                ctr = bb.center()
                out.marks.append(("slot", ctr.X, ctr.Y, ctr.Z))
                if p.collar:
                    t = p.collar_thickness_mm or p.thickness_mm or 10.0
                    lap = collar_lap(t, p.collar_lap_mm)
                    out.collars += _collar(face, s_axis, x, bb, lap)
                    out.marks.append(("collar", ctr.X, ctr.Y, ctr.Z))
    holes = [("drain", y, p.drain_radius_mm) for y in p.drains] + [
        ("scallop", y, p.scallop_radius_mm) for y in p.scallops
    ]
    if any(r for _, _, r in holes):
        pts = _outline(face)
        for kind, y, r in holes:
            z = _shell_z(pts, y) if r else None
            if z is not None and r:
                out.cutouts.append(_circle(Vector(x, y, z), Vector(1, 0, 0), 2 * r))
                out.marks.append((kind, x, y, z))
    for u, v, w, h, r in p.cutouts:
        out.cutouts.append(_plane_rect(axis, pos, u - w / 2, u + w / 2, v - h / 2, v + h / 2, r))
        at = (pos, u, v) if axis == "x" else (u, pos, v) if axis == "y" else (u, v, pos)
        kind = "cutout"
        if p.kind is MemberKind.TANK_TOP:
            kind = "manhole" if min(w, h) >= 300 else "slot_weld"
        elif p.kind is MemberKind.BRACKET and p.id.startswith("keelbkt:"):
            continue  # the shape of the bracket, not a detail
        out.marks.append((kind, at[0], at[1], at[2]))
    return out


def _floor_holes(section: Face, p: MemberPlan) -> list[Face]:
    """Lightening holes in the floor part of a web frame (ADR 044): the floor region clear
    of the shell (bottom longitudinals), the tank top and the girders, each piece rounded
    with the corner radius. Small pieces get no hole."""
    if p.floor_holes is None or p.fill_below_z is None:
        return []
    r, _fw, _ft, shell_gap, girder_gap = p.floor_holes
    inner = _offsets(section).at(shell_gap)
    if inner is None:
        return []
    x = section.center().X
    region: Shape = Face(inner[0]) & _box(
        x - 1, x + 1, -_BIG, _BIG, -_BIG, p.fill_below_z - shell_gap
    )
    for g in p.hole_girders:
        region = region - _box(x - 1, x + 1, g - girder_gap, g + girder_gap, -_BIG, _BIG)
    holes: list[Face] = []
    for piece in region.faces():
        try:
            shrunk = piece.outer_wire().offset_2d(-r, kind=Kind.INTERSECTION)
            if Face(shrunk).area <= 0:
                continue
            hole = Face(shrunk.offset_2d(r, kind=Kind.ARC))
        except Exception:
            continue
        if hole.area > (1.5 * r) ** 2:
            holes.append(hole)
    return holes


def _hole_flanges(holes: list[Face], width: float, t: float) -> list[Face]:
    """A strip of thickness t around each hole edge, to extrude across the web by width."""
    out: list[Face] = []
    for h in holes:
        try:
            w = h.outer_wire()
            out.append(Face(w.offset_2d(t, kind=Kind.ARC), [w]))
        except Exception:
            log.debug("hole flange failed")
    return out


def _pillar(solid: Shape, p: MemberPlan) -> Shape | None:
    """A tube from the tank top up to the underside of the deck girder (ADR 044)."""
    assert p.pillar is not None and p.plane is not None
    y, d, wall, z0, gap = p.pillar
    x = p.plane.position_mm
    top: float | None = None
    for f in _sections(solid, "x", x):
        cut = f & _box(x - 1, x + 1, y - 1, y + 1, -_BIG, _BIG)
        if cut.faces():
            z = cut.bounding_box().max.Z
            top = z if top is None else max(top, z)
    if top is None or top - gap <= z0 + 100:
        return None
    h = top - gap - z0
    base = Plane(origin=(x, y, z0), z_dir=(0, 0, 1))
    tube = Solid.make_cylinder(d / 2, h, base) - Solid.make_cylinder(d / 2 - wall, h, base)
    return tube


def _collar(section: Face, s_axis: str, x: float, slot: BoundBox, lap: float) -> list[Face]:
    """Collar plate around a slot in an x-plane member (ADR 042, ADR 043): the slot's box
    widened by the lap, less the profile's own footprint (the slot without its clearances),
    clipped to the section. The plate laps on the member's face; its thickness is set by
    member_shape (collar_thickness_mm, else the member's own)."""
    if s_axis == "y":
        u0, u1, v0, v1 = slot.min.Y, slot.max.Y, slot.min.Z, slot.max.Z
    else:
        u0, u1, v0, v1 = slot.min.Z, slot.max.Z, slot.min.Y, slot.max.Y
    # Across the slot (u) the clearance is 2 mm a side; along it (v) the profile ends 20 mm
    # short of the slot's far end, the end away from the shell: up from the bottom for a
    # bottom longitudinal (y plane), towards the centre line for a side one (z plane).
    far_hi = s_axis == "y" or v1 <= 0
    pv0, pv1 = (v0, v1 - 20.0) if far_hi else (v0 + 20.0, v1)

    def rect(a0: float, a1: float, b0: float, b1: float) -> Face:
        if s_axis == "y":
            return _plane_rect("x", x, a0, a1, b0, b1)
        return _plane_rect("x", x, b0, b1, a0, a1)

    plate = rect(u0 - lap, u1 + lap, v0 - lap, v1 + lap)
    profile = rect(u0 + 2.0, u1 - 2.0, pv0, pv1)
    try:
        return list((plate - profile).intersect(section).faces())
    except Exception:
        log.debug("collar at %s failed", x)
        return []


HOLE_FIT = 0.995  # a hole is cut only where it lies wholly inside the web


def _circle(center: Vector, normal: Vector, d: float) -> Face:
    return Face(Wire.make_circle(d / 2, Plane(origin=center, z_dir=normal)))


def _hole_centres(face: Face, p: MemberPlan, d: float, spacing: float) -> list[Vector]:
    """Candidate hole centres in a web face (ADR 024): floors on a horizontal line halfway
    up between the shell and the floor top, off the centre line (keel girder); rings along
    the middle of the band, evenly spread."""
    bb = face.bounding_box()
    if p.part == "floor":
        x = face.center().X
        top = p.floor_top_z if p.floor_top_z is not None else bb.max.Z
        out = []
        k = 0
        while True:
            y = (k + 0.5) * spacing
            if y > bb.max.Y and -y < bb.min.Y:
                break
            for yy in (y, -y):
                cut = face & _box(x - 1, x + 1, yy - 1, yy + 1, -_BIG, _BIG)
                if cut.faces():
                    z0 = cut.bounding_box().min.Z
                    out.append(Vector(x, yy, (z0 + top) / 2))
            k += 1
        return out
    if p.ring_depth_mm is None:
        return []
    mid = _offsets(face).at(p.ring_start_mm + p.ring_depth_mm / 2)
    if mid is None:
        return []
    wire = mid[0]
    n = int(wire.length // spacing)
    return [wire.position_at((i + 0.5) / n) for i in range(n)] if n > 0 else []


def _with_holes(layer_face: Face, p: MemberPlan, normal: Vector) -> Shape:
    d = p.hole_diameter_mm
    if not d:
        return layer_face
    spacing = p.hole_spacing_mm or 2.5 * d
    out: Shape = layer_face
    for c in _hole_centres(layer_face, p, d, spacing):
        hole = _circle(c, normal, d)
        try:
            inside = (layer_face & hole).area
        except Exception:
            continue
        if inside >= HOLE_FIT * hole.area:
            out = out - hole
    return out


def member_shape(solid: Shape, p: MemberPlan) -> tuple[float, Shape, list[Mark]] | None:
    """(moulded area, member solid, detail marks) or None when the plane misses the shell."""
    assert p.plane is not None
    if p.pillar is not None:
        tube = _pillar(solid, p)
        if tube is None:
            return None
        return 0.0, tube, []
    faces = _sections(solid, p.plane.axis.value, p.plane.position_mm)
    if not faces:
        return None
    normal = Vector(*_AXES[p.plane.axis.value])
    area = 0.0
    parts: list[Solid] = []
    split = _connection_layers if p.part is not None else _layers
    layers = [(f, layer) for f in faces for layer in split(f, p)]
    snipes: list[Face] = []
    if p.snipe_angle_deg and p.profile is not None:
        for f, layer in layers:
            if layer.web:
                for w in _cut(_clip(layer.face, p), p).faces():
                    snipes += _snipes(w, p, f)
    details: dict[int, _Details] = {}
    if p.slots or p.drains or p.scallops or p.cutouts:
        for f in faces:
            details[id(f)] = _details(f, p)
    holes: dict[int, list[Face]] = {}
    if p.floor_holes is not None:
        for f in faces:
            holes[id(f)] = _floor_holes(f, p)
            for h in holes[id(f)]:
                c = h.center()
                details.setdefault(id(f), _Details([], [], [])).marks.append(
                    ("lightening", c.X, c.Y, c.Z)
                )
    marks = [m for d in details.values() for m in d.marks]
    collared: set[int] = set()
    flanged: set[int] = set()
    for f, layer in layers:
        # Clip the planar face, then extrude: far cheaper than clipping solids.
        web = _cut(_clip(layer.face, p), p)
        for tri in snipes:
            web = web - tri
        d = details.get(id(f))
        if d and d.cutouts:
            web = web - Compound(d.cutouts)
        if d and d.collars and layer.web and id(f) not in collared:
            collared.add(id(f))
            t = p.collar_thickness_mm or (layer.hi - layer.lo)
            parts += [_slab(c, normal, layer.hi, layer.hi + t) for c in d.collars]
        if layer.web and p.hole_diameter_mm:
            web = Compound([_with_holes(f, p, normal) for f in web.faces()])
        hs = holes.get(id(f))
        if hs and layer.web:
            web = web - Compound(hs)
            if p.floor_holes and p.floor_holes[1] and id(f) not in flanged:
                flanged.add(id(f))
                _r, fw, ft, _s, _g = p.floor_holes
                lo, hi = _interval(0, fw, (layer.lo + layer.hi) / 2)
                parts += [_slab(c, normal, lo, hi) for c in _hole_flanges(hs, fw, ft)]
        for clipped in web.faces():
            if layer.web:
                area += clipped.area
            parts.append(_slab(clipped, normal, layer.lo, layer.hi))
    if not parts:
        return None
    return area, parts[0] if len(parts) == 1 else Compound(parts), marks


def build(solid: Shape, p: MemberPlan) -> MemberGeometry:
    try:
        result = member_shape(solid, p)
    except Exception as exc:  # OCCT failures: report per member, keep going
        log.warning("member %s failed: %s", p.id, exc)
        return MemberGeometry(p.id, 0.0, 0.0, _empty(), error=str(exc) or type(exc).__name__)
    if result is None:
        return MemberGeometry(p.id, 0.0, 0.0, _empty(), error=NO_INTERSECTION)
    area, shape, marks = result
    return MemberGeometry(
        p.id,
        area,
        shape.volume,
        triangulate(shape, MEMBER_DEFLECTION, MEMBER_ANGULAR),
        marks=tuple((k, round(x, 1), round(y, 1), round(z, 1)) for k, x, y, z in marks),
    )


def thicken_faces(faces: list[Face], member_id: str, thickness: float) -> MemberGeometry:
    """Plates from shell faces: each face thickened along its normal (outward for a solid's
    faces when thickness > 0). OCCT can't offset a B-spline face that is only C0 (creases
    between knot spans, common in exported hull surfaces); such a face is split at its C0
    knots first and the pieces are thickened one by one. A piece that still fails is
    thickened on its mesh, which is display-only: its volume is then area x thickness."""
    solids: list[Shape] = []
    meshes: list[TriMesh] = []
    volume = 0.0
    failed = 0
    split = 0
    for f in faces:
        try:
            solid = Solid.thicken(f, thickness)
            solids.append(solid)
            volume += solid.volume
            continue
        except Exception:
            pass
        split += 1
        for piece in _split_c0(f):
            try:
                solid = Solid.thicken(piece, thickness)
                solids.append(solid)
                volume += piece.area * abs(thickness)
            except Exception:
                failed += 1
                surface = triangulate(piece, 2 * MEMBER_DEFLECTION, 2 * MEMBER_ANGULAR)
                meshes.append(_thicken_mesh(surface, thickness))
                volume += piece.area * abs(thickness)
    if split:
        log.info("%s: %d of %d faces split at C0 knots", member_id, split, len(faces))
    if failed:
        log.warning("%s: %d face piece(s) thickened on the mesh only", member_id, failed)
    if solids:
        meshes.append(triangulate(Compound(solids), MEMBER_DEFLECTION, MEMBER_ANGULAR))
    return MemberGeometry(
        member_id, sum(f.area for f in faces), volume, _concat(meshes), mesh_only=failed
    )


def _split_c0(face: Face) -> list[Face]:
    """The face split where its surface is less than C2 continuous (at least the face)."""
    try:
        divide = ShapeUpgrade_ShapeDivideContinuity(face.wrapped)
        divide.SetSurfaceCriterion(GeomAbs_C2)
        divide.SetBoundaryCriterion(GeomAbs_C2)
        divide.SetPCurveCriterion(GeomAbs_C2)
        divide.Perform()
        pieces = Shape.cast(divide.Result()).faces()
    except Exception:
        return [face]
    return list(pieces) or [face]


def _thicken_mesh(mesh: TriMesh, thickness: float) -> TriMesh:
    """A closed slab from a surface mesh: the surface, its offset along the vertex normals
    and walls along the open borders."""
    v, t = mesh.vertices, mesh.triangles
    if len(t) == 0:
        return mesh
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    vn = np.zeros_like(v)
    for k in range(3):
        np.add.at(vn, t[:, k], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    n = len(v)
    verts = np.vstack([v, v + vn * thickness])
    tris = [t[:, ::-1], t + n]
    edges = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    key = np.sort(edges, axis=1)
    _, inverse, counts = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    border = edges[counts[inverse.reshape(-1)] == 1]
    if len(border):
        a, b = border[:, 0], border[:, 1]
        tris += [np.column_stack([a, b, b + n]), np.column_stack([a, b + n, a + n])]
    return TriMesh(verts, np.vstack(tris).astype(np.int64))


def _concat(meshes: list[TriMesh]) -> TriMesh:
    meshes = [m for m in meshes if len(m.triangles)]
    if not meshes:
        return _empty()
    offsets = np.cumsum([0] + [len(m.vertices) for m in meshes[:-1]])
    return TriMesh(
        np.vstack([m.vertices for m in meshes]),
        np.vstack([m.triangles + o for m, o in zip(meshes, offsets, strict=True)]),
    )


def _empty() -> TriMesh:
    z: NDArray[np.float64] = np.zeros((0, 3))
    return TriMesh(z, np.zeros((0, 3), np.int64))
