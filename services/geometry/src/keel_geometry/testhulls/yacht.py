"""20 m motor-yacht-like test hull with a deck above the waterline.

Analytic form, closed solid (two hull sides + flat deck at z = D):

    y(x, z) = B/2 * (1 - xi^2) * (1 - (1 - z/D)^4),   xi = 2x/L - 1

Fuller sections than Wigley (round bilge, near-vertical topsides), pointed ends.
mm, x forward from the aft end, y to port, z up from the keel (ADR 004).
"""

from __future__ import annotations

from build123d import Face, Shell, Solid, Wire

YACHT_L = 20_000.0
YACHT_B = 5_000.0
YACHT_D = 2_600.0


def half_breadth(x: float, z: float, length: float, beam: float, depth: float) -> float:
    xi = 2 * x / length - 1
    return beam / 2 * (1 - xi**2) * (1 - (1 - z / depth) ** 4)


def yacht(
    length: float = YACHT_L,
    beam: float = YACHT_B,
    depth: float = YACHT_D,
    nx: int = 41,
    nz: int = 17,
) -> Solid:
    def side(sign: float) -> Face:
        rows = []
        for j in range(nz):
            z = depth * j / (nz - 1)
            rows.append(
                [
                    (
                        length * i / (nx - 1),
                        sign * half_breadth(length * i / (nx - 1), z, length, beam, depth),
                        z,
                    )
                    for i in range(nx)
                ]
            )
        return Face.make_surface_from_array_of_points(rows)

    port, stbd = side(1.0), side(-1.0)
    deck_edges = [
        e for f in (port, stbd) for e in f.edges() if abs(e.center().Z - depth) < 1e-6 * length
    ]
    return Solid(Shell([port, stbd, Face(Wire(deck_edges))]))
