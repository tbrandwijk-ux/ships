"""Member planning: which members exist, where, and with which scantlings.

Pure functions on (bounding box, grid, parameters); no geometry kernel, so this is fast and
easy to test. Geometry is made from the plan in ``geometry.py``.

Every default below is an ASSUMPTION documented in ADR 007. They are placeholders for the
rule engine (iteration 4) and for the client's own practice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from keel_schema import (
    BoundingBox,
    ConnectionType,
    GeneratorParams,
    Grid,
    Material,
    MemberKind,
    MemberPlane,
    PlaneAxis,
    PlatingSide,
    Profile,
    ProfileType,
    StructuralSystem,
)

from keel_geometry import grid as gridlib
from keel_geometry.structure import profiles

LONGITUDINAL_SYSTEM_MIN_LENGTH_M = 60.0
END_MARGIN_MM = 1.0  # frames this close to the hull ends get no member


@dataclass(frozen=True)
class MemberPlan:
    id: str
    kind: MemberKind
    name: str
    material: Material
    plane: MemberPlane | None = None
    zone_id: str | None = None
    frame: int | None = None
    thickness_mm: float | None = None
    web_height_mm: float | None = None
    profile: Profile | None = None
    # Geometry recipe (see geometry.py): ring depth from the shell, x-clip and z-clip.
    ring_depth_mm: float | None = None  # None = full section face
    x_range: tuple[float, float] | None = None
    z_max: float | None = None
    # Further bounds of hand-placed members (ADR 015).
    y_range: tuple[float, float] | None = None
    z_min: float | None = None
    # Boxes (x0, x1, y0, y1, z0, z1) cut out of the face: hand-placed plates this generated
    # member crosses (trim.py).
    cuts: tuple[tuple[float, float, float, float, float, float], ...] = ()
    body: str = "hull"  # which solid the member plane sections (ADR 017)
    # Solid recipe (see geometry.py): which way the thickness goes from the moulded plane
    # (+1 along the plane normal, -1 against it, 0 centred) and where the web starts,
    # measured inward from the shell's moulded line.
    side: int = 1
    ring_start_mm: float = 0.0
    # Frame connections (ADR 022, connections.py): which part of a split frame ring this is,
    # with the levels the geometry needs. None = the member as planned above.
    part: str | None = None  # "side", "beam", "floor", "bracket_deck", "bracket_bottom"
    split_deck: bool = False  # the ring is cut at the deck beam
    split_bottom: bool = False  # the ring is cut at the floor top
    floor_top_z: float | None = None
    arm_mm: float | None = None
    # Deep edits (ADR 024): lightening holes in the web, rounded inner corners of a ring.
    hole_diameter_mm: float | None = None
    hole_spacing_mm: float | None = None
    corner_radius_mm: float | None = None
    # Snipes at the free ends of a profile (ADR 026).
    snipe_angle_deg: float | None = None
    snipe_toe_mm: float | None = None
    # Detailing (ADR 040, detail.py): slots (axis of the passing longitudinal, its plane
    # position, half width, depth from the shell), drain holes and scallops at the shell.
    slots: tuple[tuple[str, float, float, float], ...] = ()
    drains: tuple[float, ...] = ()  # y positions
    drain_radius_mm: float | None = None
    scallops: tuple[float, ...] = ()  # y positions
    scallop_radius_mm: float | None = None
    # Collar plates where a slot passes a watertight member (ADR 042).
    collar: bool = False
    collar_lap_mm: float | None = None  # None = collar_lap(thickness) (ADR 043)
    collar_thickness_mm: float | None = None  # None = the member's thickness
    # Hand cut-outs on the member's plane (ADR 042): (u, v, width, height, radius).
    cutouts: tuple[tuple[float, float, float, float, float], ...] = ()
    deck_connection: ConnectionType | None = None  # frames: shown on the member card
    bottom_connection: ConnectionType | None = None


@dataclass(frozen=True)
class Dimensions:
    length_m: float
    beam_m: float
    depth_m: float


def dimensions(bbox: BoundingBox) -> Dimensions:
    return Dimensions(
        length_m=(bbox.max.x - bbox.min.x) / 1000,
        beam_m=(bbox.max.y - bbox.min.y) / 1000,
        depth_m=(bbox.max.z - bbox.min.z) / 1000,
    )


def _round_to(value: float, step: float) -> float:
    return float(round(value / step) * step)


def resolve(
    params: GeneratorParams,
    bbox: BoundingBox,
    grid: Grid,
    widest_x: float | None = None,
) -> GeneratorParams:
    """Fill every None parameter with a default derived from the main dimensions.

    ``widest_x`` is the x of the widest hull section (``widest_section_x``); it places the
    default keerspant. Without it, the middle of the bounding box is used.
    """
    d = dimensions(bbox)
    al = params.material is Material.ALUMINIUM
    factor = 1.25 if al else 1.0  # ASSUMPTION: aluminium ~25 % thicker than steel

    shell_t = params.shell_thickness_mm or max(4.0, round((5.5 + 0.04 * d.length_m) * factor))
    deck_t = params.deck_thickness_mm or max(4.0, shell_t - 1)
    bhd_t = params.bulkhead_thickness_mm or max(4.0, shell_t - 1.5)

    systems = dict(params.systems)
    for z in grid.frames.zones:
        if z.id not in systems:
            longitudinal = z.id == "mid" and d.length_m >= LONGITUDINAL_SYSTEM_MIN_LENGTH_M
            systems[z.id] = (
                StructuralSystem.LONGITUDINAL if longitudinal else StructuralSystem.TRANSVERSE
            )

    girder_h = params.girder_height_mm or max(
        400.0, _round_to(250 + 20 * d.beam_m + 50 * 0.6 * d.depth_m, 50)
    )
    girder_y = params.girder_y_mm
    if girder_y is None:
        girder_y = [0.0]
        if d.beam_m > 8:
            q = _round_to(d.beam_m * 1000 / 4, 50)
            girder_y = [-q, 0.0, q]

    web_h = params.web_frame_height_mm or max(200.0, _round_to(0.1 * d.depth_m * 1000, 50))
    ptype = ProfileType.FB if al else ProfileType.HP
    frame_profile = (
        params.frame_profile
        or profiles.smallest_with_height(ptype, 20 * d.depth_m + 60).designation
    )
    long_profile = (
        params.longitudinal_profile
        or profiles.smallest_with_height(ptype, 15 * d.depth_m + 60).designation
    )

    bulkheads = params.bulkhead_frames
    if bulkheads is None:
        bulkheads = default_bulkhead_frames(bbox, grid)

    turning = params.turning_frame
    if turning is None:
        x = widest_x if widest_x is not None else (bbox.min.x + bbox.max.x) / 2
        turning = _nearest_frame([(f.number, f.x) for f in gridlib.frames(grid.frames)], x)

    return GeneratorParams(
        material=params.material,
        systems=systems,
        web_frame_every=params.web_frame_every,
        bulkhead_frames=sorted(set(bulkheads)),
        girder_y_mm=sorted(girder_y),
        girder_height_mm=girder_h,
        web_frame_height_mm=web_h,
        frame_profile=frame_profile,
        longitudinal_profile=long_profile,
        shell_thickness_mm=shell_t,
        deck_thickness_mm=deck_t,
        bulkhead_thickness_mm=bhd_t,
        plating_side=params.plating_side,
        turning_frame=turning,
        # ASSUMPTION (ADR 017): deckhouses in the hull material unless set; steel hulls with
        # aluminium houses (common on yachts) are one parameter away.
        superstructure_material=params.superstructure_material or params.material,
        deck_connection=params.deck_connection,
        bottom_connection=params.bottom_connection,
        connection_ranges=params.connection_ranges,
        bracket_arm_factor=params.bracket_arm_factor,
        floor_height_mm=params.floor_height_mm or girder_h,
        floor_thickness_mm=params.floor_thickness_mm or bhd_t,
        slots=params.slots,
        drain_hole_radius_mm=params.drain_hole_radius_mm,
        scallop_radius_mm=params.scallop_radius_mm,
        collars=params.collars,
        collar_lap_mm=params.collar_lap_mm,
        collar_thickness_mm=params.collar_thickness_mm,
        plate_length_mm=params.plate_length_mm,
        plate_width_mm=params.plate_width_mm,
        block_length_mm=params.block_length_mm,
        split_oversize=params.split_oversize,
    )


def _nearest_frame(frames: list[tuple[int, float]], x: float) -> int:
    return min(frames, key=lambda f: abs(f[1] - x))[0]


def default_bulkhead_frames(bbox: BoundingBox, grid: Grid) -> list[int]:
    """Aft peak and collision bulkhead, plus evenly spaced ones in between.

    ASSUMPTION (ADR 007): collision bulkhead at 0.065 L from the fore end (SOLAS range
    0.05-0.08 L from the FP), aft peak bulkhead at 0.08 L from the aft end, total number of
    transverse bulkheads 3 below 65 m, 4 below 85 m, then one more per 20 m.
    """
    d = dimensions(bbox)
    length = bbox.max.x - bbox.min.x
    frames = [(f.number, f.x) for f in gridlib.frames(grid.frames)]
    frames = [f for f in frames if bbox.min.x < f[1] < bbox.max.x]
    if len(frames) < 3:
        return []
    collision = _nearest_frame(frames, bbox.max.x - 0.065 * length)
    aft_peak = _nearest_frame(frames, bbox.min.x + 0.08 * length)
    if d.length_m < 65:
        total = 3
    elif d.length_m < 85:
        total = 4
    else:
        total = 4 + math.ceil((d.length_m - 85) / 20)
    xs = dict(frames)
    inner = total - 2
    out = {aft_peak, collision}
    for k in range(1, inner + 1):
        x = xs[aft_peak] + (xs[collision] - xs[aft_peak]) * k / (inner + 1)
        out.add(_nearest_frame(frames, x))
    return sorted(out)


def plan(params: GeneratorParams, bbox: BoundingBox, grid: Grid) -> list[MemberPlan]:
    """All members for resolved parameters (call ``resolve`` first)."""
    assert params.bulkhead_frames is not None and params.girder_y_mm is not None
    mat = params.material
    out: list[MemberPlan] = []
    bulkheads = set(params.bulkhead_frames)
    frame_profile = profiles.get(params.frame_profile or "")
    long_profile = profiles.get(params.longitudinal_profile or "")
    zones = {z.id: z for z in grid.frames.zones}

    # Transverse members, frame by frame.
    for fr in gridlib.frames(grid.frames):
        if not bbox.min.x + END_MARGIN_MM < fr.x < bbox.max.x - END_MARGIN_MM:
            continue
        zone = zones[fr.zone_id]
        system = params.systems.get(zone.id, StructuralSystem.TRANSVERSE)
        plane = MemberPlane(axis=PlaneAxis.X, position_mm=fr.x)
        if fr.number in bulkheads:
            out.append(
                MemberPlan(
                    id=f"bhd:{fr.number}",
                    kind=MemberKind.BULKHEAD,
                    name=f"Bulkhead Fr {fr.number}",
                    material=mat,
                    plane=plane,
                    zone_id=zone.id,
                    frame=fr.number,
                    thickness_mm=params.bulkhead_thickness_mm,
                )
            )
        elif (fr.number - zone.from_frame) % params.web_frame_every == 0:
            out.append(
                MemberPlan(
                    id=f"web:{fr.number}",
                    kind=MemberKind.WEB_FRAME,
                    name=f"Web frame Fr {fr.number}",
                    material=mat,
                    plane=plane,
                    zone_id=zone.id,
                    frame=fr.number,
                    thickness_mm=params.bulkhead_thickness_mm,
                    web_height_mm=params.web_frame_height_mm,
                    ring_depth_mm=params.web_frame_height_mm,
                )
            )
        elif system is StructuralSystem.TRANSVERSE:
            out.append(
                MemberPlan(
                    id=f"frame:{fr.number}",
                    kind=MemberKind.FRAME,
                    name=f"Frame Fr {fr.number}",
                    material=mat,
                    plane=plane,
                    zone_id=zone.id,
                    frame=fr.number,
                    profile=frame_profile,
                    ring_depth_mm=frame_profile.height_mm,
                )
            )

    # Longitudinals in zones with a longitudinal system (merged over adjacent zones).
    long_ranges = _x_ranges(grid, params)
    lt = grid.longitudinals
    beam_half = (bbox.max.y - bbox.min.y) / 2
    depth = bbox.max.z - bbox.min.z
    for x0, x1 in long_ranges:
        tag = f"{round(x0)}"
        # Bottom and deck longitudinals: y planes over the flat part of the bottom.
        for y in gridlib.plane_positions(-0.8 * beam_half, 0.8 * beam_half, lt.y_spacing_mm):
            if any(abs(y - g) < 1 for g in params.girder_y_mm):
                continue
            out.append(
                MemberPlan(
                    id=f"long:y:{round(y)}:{tag}",
                    kind=MemberKind.LONGITUDINAL,
                    name=f"Longitudinal y {round(y)}",
                    material=mat,
                    plane=MemberPlane(axis=PlaneAxis.Y, position_mm=y),
                    profile=long_profile,
                    ring_depth_mm=long_profile.height_mm,
                    x_range=(x0, x1),
                )
            )
        # Side longitudinals: z planes between bilge and deck.
        z_lo = bbox.min.z + 0.15 * depth
        z_hi = bbox.min.z + 0.9 * depth
        for z in gridlib.plane_positions(z_lo, z_hi, lt.z_spacing_mm):
            out.append(
                MemberPlan(
                    id=f"long:z:{round(z)}:{tag}",
                    kind=MemberKind.LONGITUDINAL,
                    name=f"Longitudinal z {round(z)}",
                    material=mat,
                    plane=MemberPlane(axis=PlaneAxis.Z, position_mm=z),
                    profile=long_profile,
                    ring_depth_mm=long_profile.height_mm,
                    x_range=(x0, x1),
                )
            )

    # Bottom girders over the full length.
    for y in params.girder_y_mm:
        if not bbox.min.y < y < bbox.max.y:
            continue
        name = "Middenzaathout" if abs(y) < 1 else f"Zijzaathout y {round(y)}"
        out.append(
            MemberPlan(
                id=f"girder:{round(y)}",
                kind=MemberKind.GIRDER,
                name=name,
                material=mat,
                plane=MemberPlane(axis=PlaneAxis.Y, position_mm=y),
                thickness_mm=params.bulkhead_thickness_mm,
                web_height_mm=params.girder_height_mm,
                z_max=bbox.min.z + (params.girder_height_mm or 0),
            )
        )
    return out


def _x_ranges(grid: Grid, params: GeneratorParams) -> list[tuple[float, float]]:
    ranges: list[tuple[float, float]] = []
    for z in grid.frames.zones:
        if params.systems.get(z.id) is not StructuralSystem.LONGITUDINAL:
            continue
        x0, x1 = (
            gridlib.frame_x(grid.frames, z.from_frame),
            gridlib.frame_x(grid.frames, z.to_frame),
        )
        if ranges and abs(ranges[-1][1] - x0) < 1e-6:
            ranges[-1] = (ranges[-1][0], x1)
        else:
            ranges.append((x0, x1))
    return ranges


def orient(
    plans: list[MemberPlan], params: GeneratorParams, bbox: BoundingBox, grid: Grid
) -> list[MemberPlan]:
    """Set the thickness side and web start of every member (after edits, so moved and added
    members follow the same rules).

    Rules (ADR 010, keerspant rule decided by the client 2026-12-09):
    - transverse members (bulkheads, web frames, frames) take their thickness towards the
      keerspant (``params.turning_frame``); members on the keerspant are centred;
    - with plating inside the model surface, webs start at the inner side of the shell
      plating (shell thickness in from the model surface).
    ASSUMPTIONS, to be confirmed by the client:
    - bottom/deck longitudinals (y planes) towards the centreline, side longitudinals
      (z planes) downwards;
    - the centre girder is centred on the centreline, side girders thicken towards it.
    """
    turning = params.turning_frame if params.turning_frame is not None else 0
    x_turn = gridlib.frame_x(grid.frames, turning)
    inside = params.plating_side is PlatingSide.INSIDE
    start = (params.shell_thickness_mm or 0.0) if inside else 0.0
    return [replace(p, side=_side(p, x_turn), ring_start_mm=start) for p in plans]


def _side(p: MemberPlan, x_turn: float) -> int:
    if p.plane is None:
        return 1
    pos = p.plane.position_mm
    if p.plane.axis is PlaneAxis.X:
        if abs(pos - x_turn) < 1.0:
            return 0
        return 1 if pos < x_turn else -1
    if p.plane.axis is PlaneAxis.Y:
        if p.kind is MemberKind.GIRDER and abs(pos) < 1:
            return 0
        return -1 if pos > 0 else 1
    return -1
