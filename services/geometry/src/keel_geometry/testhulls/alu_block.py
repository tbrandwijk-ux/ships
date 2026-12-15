"""Aluminium yacht midship block with a V-bottom, for the aluminium longitudinal style (ADR 044).

A generic prismatic block of a ~40 m motor yacht: B = 9.0 m, D = 4.2 m, V-bottom with a
smooth bilge, vertical topsides and a flat deck, x = 0..12 m. Own geometry.
mm, ship axes (ADR 004).
"""

from __future__ import annotations

from build123d import Face, Line, Solid, Spline, Vector, Wire, extrude

BLOCK_B = 9_000.0
BLOCK_D = 4_200.0
BLOCK_X0 = 0.0
BLOCK_LEN = 12_000.0


def alu_block(
    beam: float = BLOCK_B, depth: float = BLOCK_D, x0: float = BLOCK_X0, length: float = BLOCK_LEN
) -> Solid:
    h = beam / 2

    def p(y: float, z: float) -> Vector:
        return Vector(x0, y, z)

    chine = (0.70 * h, 0.225 * depth)  # end of the straight V-bottom
    bilge = (0.91 * h, 0.36 * depth)
    side = (h, 0.62 * depth)
    edges = []
    for s in (1, -1):
        bottom = Line(p(0, 0), p(s * chine[0], chine[1]))
        curve = Spline(
            p(s * chine[0], chine[1]),
            p(s * bilge[0], bilge[1]),
            p(s * side[0], side[1]),
            tangents=[Vector(0, s * 0.96, 0.29), Vector(0, 0, 1)],
        )
        top = Line(p(s * side[0], side[1]), p(s * h, depth))
        edges += [bottom, curve, top]
    edges.append(Line(p(h, depth), p(-h, depth)))
    section = Face(Wire(edges))
    solid = extrude(section, amount=length, dir=(1, 0, 0))
    return solid.solids()[0]
