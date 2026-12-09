"""Displacement, waterline length and beam from the shell mesh.

The rule check needs mLDC, LWL and BWL, which a skin model doesn't carry. They are
integrated from station sections of the slicing mesh (the same mesh as the grid lines):
each section is chained into closed rings, clipped at the waterline and its area summed
(trapezoidal rule over the stations).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from keel_geometry.slicing import TriMesh, section

SEAWATER_T_M3 = 1.025
STATIONS = 81
JOIN_TOLERANCE_MM = 1.0


@dataclass(frozen=True)
class Hydrostatics:
    volume_m3: float
    displacement_t: float
    lwl_m: float
    bwl_m: float
    waterline_z_mm: float
    x_aft_mm: float  # aft end of the waterline
    x_fore_mm: float


def _rings(polylines: list[list[float]]) -> list[NDArray[np.float64]]:
    """Chain open polylines end to end (faces of the shell are meshed separately, so one
    section comes out in pieces) and close every chain."""
    pieces = [np.asarray(p).reshape(-1, 3)[:, 1:] for p in polylines if len(p) >= 6]
    rings: list[NDArray[np.float64]] = []
    while pieces:
        chain = pieces.pop()
        grown = True
        while grown and pieces:
            grown = False
            for i, q in enumerate(pieces):
                if np.linalg.norm(chain[-1] - q[0]) < JOIN_TOLERANCE_MM:
                    chain = np.vstack([chain, q[1:]])
                elif np.linalg.norm(chain[-1] - q[-1]) < JOIN_TOLERANCE_MM:
                    chain = np.vstack([chain, q[::-1][1:]])
                elif np.linalg.norm(chain[0] - q[-1]) < JOIN_TOLERANCE_MM:
                    chain = np.vstack([q[:-1], chain])
                elif np.linalg.norm(chain[0] - q[0]) < JOIN_TOLERANCE_MM:
                    chain = np.vstack([q[::-1][:-1], chain])
                else:
                    continue
                pieces.pop(i)
                grown = True
                break
        rings.append(chain)
    return rings


def _clip_below(ring: NDArray[np.float64], z: float) -> NDArray[np.float64]:
    """Sutherland-Hodgman clip of a closed (y, z) polygon to the half plane below z."""
    out: list[NDArray[np.float64]] = []
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        a_in, b_in = a[1] <= z, b[1] <= z
        if a_in:
            out.append(a)
        if a_in != b_in:
            u = (z - a[1]) / (b[1] - a[1])
            out.append(a + u * (b - a))
    return np.asarray(out) if out else np.zeros((0, 2))


def _area(poly: NDArray[np.float64]) -> float:
    if len(poly) < 3:
        return 0.0
    y, z = poly[:, 0], poly[:, 1]
    return float(abs(np.dot(y, np.roll(z, -1)) - np.dot(z, np.roll(y, -1))) / 2)


def station(mesh: TriMesh, x: float, waterline_z: float) -> tuple[float, float]:
    """(Immersed area in mm², waterline beam in mm) of the section at x."""
    area = 0.0
    ys: list[float] = []
    for ring in _rings(section(mesh, 0, x)):
        clipped = _clip_below(ring, waterline_z)
        area += _area(clipped)
        at_wl = clipped[np.abs(clipped[:, 1] - waterline_z) < 1e-6] if len(clipped) else clipped
        ys += [float(v) for v in at_wl[:, 0]] if len(at_wl) else []
    beam = max(ys) - min(ys) if len(ys) >= 2 else 0.0
    return area, beam


def hydrostatics(mesh: TriMesh, waterline_z: float) -> Hydrostatics:
    v = mesh.vertices
    x0, x1 = float(v[:, 0].min()), float(v[:, 0].max())
    y0, y1 = float(v[:, 1].min()), float(v[:, 1].max())
    half_model = y0 > -0.05 * (y1 - y0)  # only the port side is modelled
    xs = np.linspace(x0, x1, STATIONS)[1:-1]
    data = [station(mesh, float(x), waterline_z) for x in xs]
    areas = np.array([a for a, _ in data])
    beams = np.array([b for _, b in data])
    if half_model:
        areas, beams = areas * 2, beams * 2
    volume = float(np.trapezoid(areas, xs)) / 1e9
    wet = np.nonzero(areas > 0)[0]
    if len(wet) == 0:
        return Hydrostatics(0.0, 0.0, 0.0, 0.0, waterline_z, x0, x0)
    step = xs[1] - xs[0]
    # The waterline ends between the last wet and the first dry station: take half a step.
    xa = max(x0, float(xs[wet[0]]) - step / 2)
    xf = min(x1, float(xs[wet[-1]]) + step / 2)
    return Hydrostatics(
        volume_m3=volume,
        displacement_t=volume * SEAWATER_T_M3,
        lwl_m=float(xf - xa) / 1000,
        bwl_m=float(beams.max()) / 1000,
        waterline_z_mm=waterline_z,
        x_aft_mm=float(xa),
        x_fore_mm=float(xf),
    )
