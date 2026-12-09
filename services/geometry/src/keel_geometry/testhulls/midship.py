"""Simple cargo-ship midship block: prismatic, flat bottom, vertical sides, bilge radius.

Parallel midbody of a ~120 m general cargo ship: B = 20 m, D = 10 m, bilge radius 2 m,
flat deck, over 30 m (x = 45..75 m, so frames are numbered as in a real ship).
mm, ship axes (ADR 004).
"""

from __future__ import annotations

from build123d import Align, Axis, Box, Location, Solid, fillet

MID_B = 20_000.0
MID_D = 10_000.0
MID_BILGE_R = 2_000.0
MID_X0 = 45_000.0
MID_LEN = 30_000.0


def midship_block(
    beam: float = MID_B,
    depth: float = MID_D,
    bilge: float = MID_BILGE_R,
    x0: float = MID_X0,
    length: float = MID_LEN,
) -> Solid:
    box = Location((x0, -beam / 2, 0)) * Box(
        length, beam, depth, align=(Align.MIN, Align.MIN, Align.MIN)
    )
    bilge_edges = box.edges().filter_by(Axis.X).filter_by_position(Axis.Z, -1, 1)
    result = fillet(bilge_edges, bilge)
    return result.solids()[0]
