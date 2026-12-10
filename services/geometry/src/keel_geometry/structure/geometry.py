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
        for clipped in _cut(_clip(layer.face, p), p).faces():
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
