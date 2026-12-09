"""Wigley hull: y = B/2 * (1 - (2x/L)^2) * (1 - (z/T)^2).

Classic analytic benchmark hull. Generated here as a closed solid: port and starboard hull
surfaces (B-spline through sampled points) plus a flat deck at the waterline (z = T).

Coordinates (ADR 004): millimetres, x forward from the aft end, y to port, z up from the
keel. Known closed-form values used in tests: waterplane area = 2/3 * L * B,
displacement volume = 4/9 * L * B * T (block coefficient 4/9).
"""

from __future__ import annotations

from build123d import Face, Shell, Solid, Wire

DEFAULT_L = 100_000.0
DEFAULT_B = 10_000.0
DEFAULT_T = 6_250.0


def half_breadth(x: float, z: float, length: float, beam: float, draft: float) -> float:
    """Wigley half-breadth for x in [0, L] (aft to fore) and z in [0, T] (keel to waterline)."""
    xi = 2 * (x - length / 2) / length
    zeta = (z - draft) / draft
    return beam / 2 * (1 - xi**2) * (1 - zeta**2)


def _side(sign: float, length: float, beam: float, draft: float, nx: int, nz: int) -> Face:
    rows = []
    for j in range(nz):
        z = draft * j / (nz - 1)
        row = []
        for i in range(nx):
            x = length * i / (nx - 1)
            row.append((x, sign * half_breadth(x, z, length, beam, draft), z))
        rows.append(row)
    return Face.make_surface_from_array_of_points(rows)


def wigley(
    length: float = DEFAULT_L,
    beam: float = DEFAULT_B,
    draft: float = DEFAULT_T,
    nx: int = 41,
    nz: int = 13,
) -> Solid:
    port = _side(1.0, length, beam, draft, nx, nz)
    stbd = _side(-1.0, length, beam, draft, nx, nz)
    deck_edges = [
        e for f in (port, stbd) for e in f.edges() if abs(e.center().Z - draft) < 1e-6 * length
    ]
    deck = Face(Wire(deck_edges))
    return Solid(Shell([port, stbd, deck]))
