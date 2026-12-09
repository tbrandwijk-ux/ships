"""Plane sections of the shell for display, computed on the OCCT triangulation.

Why a mesh and not exact B-rep sections (ADR 006): exact OCCT plane sections cost
~25-60 ms per plane on a modest hull (8 s for 150 frames), far from "live". The mesh used
here is OCCT's own triangulation at a chordal deviation of 5e-5 of the diagonal; on the
Wigley hull the midship girth differs < 0.05 % from the analytic value. Members generated in
iteration 2 use exact sections.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from build123d import Shape
from numpy.typing import NDArray
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location

RELATIVE_DEFLECTION = 5e-5
ANGULAR_DEFLECTION = 0.1


@dataclass(frozen=True)
class TriMesh:
    vertices: NDArray[np.float64]  # (n, 3) mm
    triangles: NDArray[np.int64]  # (m, 3) vertex indices

    def save(self, path: str) -> None:
        np.savez_compressed(path, vertices=self.vertices, triangles=self.triangles)

    @classmethod
    def load(cls, path: str) -> TriMesh:
        data = np.load(path)
        return cls(vertices=data["vertices"], triangles=data["triangles"])


def triangulate(
    shape: Shape, relative: float = RELATIVE_DEFLECTION, angular: float = ANGULAR_DEFLECTION
) -> TriMesh:
    deflection = max(shape.bounding_box().diagonal * relative, 0.1)
    # Drop any earlier (finer) triangulation, which BRepMesh would otherwise keep.
    BRepTools.Clean_s(shape.wrapped)
    BRepMesh_IncrementalMesh(shape.wrapped, deflection, False, angular, True)
    verts: list[NDArray[np.float64]] = []
    tris: list[NDArray[np.int64]] = []
    offset = 0
    for face in shape.faces():
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face.wrapped, loc)
        if tri is None:
            continue
        trsf = loc.Transformation()
        n = tri.NbNodes()
        v = np.empty((n, 3))
        for i in range(n):
            p = tri.Node(i + 1).Transformed(trsf)
            v[i] = (p.X(), p.Y(), p.Z())
        t = np.array([tri.Triangle(i + 1).Get() for i in range(tri.NbTriangles())], np.int64)
        if face.wrapped.Orientation() == TopAbs_REVERSED:
            t = t[:, ::-1]  # keep triangle normals pointing out of the solid
        verts.append(v)
        tris.append(t - 1 + offset)
        offset += n
    if not verts:
        return TriMesh(np.zeros((0, 3)), np.zeros((0, 3), np.int64))
    return TriMesh(np.vstack(verts), np.vstack(tris))


def section(mesh: TriMesh, axis: int, value: float) -> list[list[float]]:
    """Polylines where the plane {coord[axis] == value} cuts the mesh.

    Each crossing point is keyed by the mesh edge it lies on, so segments from neighbouring
    triangles chain into polylines exactly.
    """
    v, t = mesh.vertices, mesh.triangles
    d = v[:, axis] - value
    d[d == 0.0] = 1e-9  # nudge vertices that lie exactly on the plane
    above = d[t] > 0  # (m, 3)
    crossing = above.any(axis=1) & ~above.all(axis=1)
    tc = t[crossing]
    if len(tc) == 0:
        return []

    # For each crossing triangle, the two edges whose ends are on opposite sides.
    segments: list[tuple[tuple[int, int], tuple[int, int]]] = []
    ab = above[crossing]
    for tri, side in zip(tc, ab, strict=True):
        keys = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if side[a] != side[b]:
                i, j = int(tri[a]), int(tri[b])
                keys.append((i, j) if i < j else (j, i))
        if len(keys) == 2:
            segments.append((keys[0], keys[1]))

    def point(key: tuple[int, int]) -> tuple[float, float, float]:
        i, j = key
        u = d[i] / (d[i] - d[j])
        p = v[i] + u * (v[j] - v[i])
        return (float(p[0]), float(p[1]), float(p[2]))

    # Chain segments into polylines via shared edge keys.
    neighbours: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for ka, kb in segments:
        neighbours.setdefault(ka, []).append(kb)
        neighbours.setdefault(kb, []).append(ka)
    visited: set[frozenset[tuple[int, int]]] = set()
    polylines: list[list[float]] = []
    # Start at chain ends (degree 1) first, then any remaining loops.
    starts = [k for k, n in neighbours.items() if len(n) == 1] + list(neighbours)
    for start in starts:
        for nxt in neighbours[start]:
            if frozenset((start, nxt)) in visited:
                continue
            chain = [start]
            prev, cur = start, nxt
            visited.add(frozenset((prev, cur)))
            chain.append(cur)
            while True:
                options = [n for n in neighbours[cur] if frozenset((cur, n)) not in visited]
                if not options:
                    break
                prev, cur = cur, options[0]
                visited.add(frozenset((prev, cur)))
                chain.append(cur)
            flat: list[float] = []
            for key in chain:
                flat.extend(round(c, 1) for c in point(key))
            polylines.append(flat)
    return polylines


def polyline_length(flat: list[float]) -> float:
    p = np.asarray(flat).reshape(-1, 3)
    return float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())


def widest_section_x(mesh: TriMesh, bins: int = 200) -> float:
    """x of the widest hull section: where the half-breadth stops growing and starts to
    shrink (the default keerspant). The middle of the plateau within 0.2 % of the maximum,
    so a parallel midbody gives its centre."""
    v = mesh.vertices
    x0, x1 = float(v[:, 0].min()), float(v[:, 0].max())
    if x1 - x0 < 1e-6:
        return x0
    idx = np.minimum(((v[:, 0] - x0) / (x1 - x0) * bins).astype(np.int64), bins - 1)
    half = np.zeros(bins)
    np.maximum.at(half, idx, np.abs(v[:, 1]))
    top = np.flatnonzero(half >= 0.998 * half.max())
    mid = (top[0] + top[-1] + 1) / 2
    return float(x0 + mid / bins * (x1 - x0))
