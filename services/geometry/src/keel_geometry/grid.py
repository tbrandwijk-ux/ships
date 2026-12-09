"""Frame table and grid logic. Pure functions, no geometry kernel.

Conventions (ADR 004, ADR 006): frame 0 at x = 0 (model zero point, usually the AP),
frame numbers increase forward, zone boundaries are on frames.
"""

from __future__ import annotations

import itertools
import math

from keel_schema import (
    BoundingBox,
    Frame,
    FrameTable,
    Grid,
    LongitudinalTable,
    SetFrameSpacing,
    SetLongitudinalSpacing,
    Zone,
)


class GridError(ValueError):
    pass


def default_frame_spacing_mm(length_mm: float) -> float:
    """Rule-of-thumb frame spacing from ship length.

    ASSUMPTION: s = 450 + 2 L (L in m, s in mm), the classic class-society standard
    spacing, rounded to 50 mm and clamped to 300..900 mm. Gives 500 mm for a 20 m yacht and
    650 mm for a 100 m ship. Users override per zone.
    """
    s = 450 + 2 * length_mm / 1000
    return float(min(900, max(300, round(s / 50) * 50)))


def default_grid(bbox: BoundingBox) -> Grid:
    """Three zones (aft 20 %, mid 60 %, fore 20 % of the length), one spacing everywhere.

    ASSUMPTION: the split is a placeholder until bulkhead positions exist (iteration 2).
    """
    x0, x1 = bbox.min.x, bbox.max.x
    length = x1 - x0
    s = default_frame_spacing_mm(length)
    # Small tolerance so a hull ending at x = 0.0000001 does not get an extra frame.
    first = math.floor(x0 / s + 1e-6)
    last = math.ceil(x1 / s - 1e-6)
    b1 = round((x0 + 0.2 * length) / s)
    b2 = round((x0 + 0.8 * length) / s)
    b1 = min(max(b1, first + 1), last - 2)
    b2 = min(max(b2, b1 + 1), last - 1)
    zones = [
        Zone(id="aft", name="Achterschip", from_frame=first, to_frame=b1, frame_spacing_mm=s),
        Zone(id="mid", name="Middenschip", from_frame=b1, to_frame=b2, frame_spacing_mm=s),
        Zone(id="fore", name="Voorschip", from_frame=b2, to_frame=last, frame_spacing_mm=s),
    ]
    longitudinal = float(round(2 * s / 50) * 50)
    return Grid(
        frames=FrameTable(zones=zones),
        longitudinals=LongitudinalTable(y_spacing_mm=longitudinal, z_spacing_mm=longitudinal),
    )


def validate(table: FrameTable) -> None:
    zones = table.zones
    if not zones:
        raise GridError("The frame table needs at least one zone.")
    ids = [z.id for z in zones]
    if len(set(ids)) != len(ids):
        raise GridError("Zone ids must be unique.")
    for z in zones:
        if z.to_frame <= z.from_frame:
            raise GridError(f"Zone '{z.name}' must contain at least one frame spacing.")
    for a, b in itertools.pairwise(zones):
        if a.to_frame != b.from_frame:
            raise GridError(f"Zones '{a.name}' and '{b.name}' are not contiguous.")


def _spacing_between(table: FrameTable, f: int) -> float:
    """Spacing between frame f and f + 1."""
    for z in table.zones:
        if z.from_frame <= f < z.to_frame:
            return z.frame_spacing_mm
    # Outside the table: extend the nearest end zone.
    return table.zones[0].frame_spacing_mm if f < 0 else table.zones[-1].frame_spacing_mm


def frame_x(table: FrameTable, number: int) -> float:
    x = 0.0
    if number >= 0:
        for f in range(number):
            x += _spacing_between(table, f)
    else:
        for f in range(number, 0):
            x -= _spacing_between(table, f)
    return x


def frames(table: FrameTable) -> list[Frame]:
    validate(table)
    first, last = table.zones[0].from_frame, table.zones[-1].to_frame
    # Walk once from frame 0 in both directions (O(n)).
    xs: dict[int, float] = {0: 0.0}
    for f in range(0, max(last, 0)):
        xs[f + 1] = xs[f] + _spacing_between(table, f)
    for f in range(-1, min(first, 0) - 1, -1):
        xs[f] = xs[f + 1] - _spacing_between(table, f)
    out: list[Frame] = []
    for z in table.zones:
        start = z.from_frame if z is table.zones[0] else z.from_frame + 1
        for n in range(start, z.to_frame + 1):
            out.append(Frame(number=n, x=xs[n], zone_id=z.id))
    return out


def set_frame_spacing(grid: Grid, op: SetFrameSpacing) -> Grid:
    """Change one zone's spacing, keeping its length as closely as whole frames allow.

    The zone side nearest frame 0 stays put; zones further away shift and are renumbered.
    A zone that contains frame 0 keeps frame 0 and adjusts both ends.
    """
    zones = [z.model_copy() for z in grid.frames.zones]
    idx = next((i for i, z in enumerate(zones) if z.id == op.zone_id), None)
    if idx is None:
        raise GridError(f"Unknown zone '{op.zone_id}'.")
    z = zones[idx]
    s_old, s_new = z.frame_spacing_mm, round(op.spacing_mm)
    fwd = max(z.to_frame, 0) - max(z.from_frame, 0)  # spacings forward of frame 0
    aft = min(z.to_frame, 0) - min(z.from_frame, 0)  # spacings aft of frame 0
    new_fwd = max(1, round(fwd * s_old / s_new)) if fwd else 0
    new_aft = max(1, round(aft * s_old / s_new)) if aft else 0
    d_fwd, d_aft = new_fwd - fwd, new_aft - aft
    for j, other in enumerate(zones):
        if j > idx:
            other.from_frame += d_fwd
            other.to_frame += d_fwd
        elif j < idx:
            other.from_frame -= d_aft
            other.to_frame -= d_aft
    z.to_frame += d_fwd
    z.from_frame -= d_aft
    z.frame_spacing_mm = float(s_new)
    table = FrameTable(zones=zones)
    validate(table)
    return grid.model_copy(update={"frames": table})


def set_longitudinal_spacing(grid: Grid, op: SetLongitudinalSpacing) -> Grid:
    lt = LongitudinalTable(
        y_spacing_mm=round(op.y_spacing_mm) if op.y_spacing_mm else None,
        z_spacing_mm=round(op.z_spacing_mm) if op.z_spacing_mm else None,
    )
    return grid.model_copy(update={"longitudinals": lt})


def plane_positions(lo: float, hi: float, spacing: float | None) -> list[float]:
    """Multiples of spacing strictly inside (lo, hi); empty when spacing is None."""
    if not spacing:
        return []
    k0 = math.floor(lo / spacing) + 1
    k1 = math.ceil(hi / spacing) - 1
    return [k * spacing for k in range(k0, k1 + 1)]
