"""Member planning: which members exist, where, and with which scantlings.

Pure functions on (bounding box, grid, parameters); no geometry kernel, so this is fast and
easy to test. Geometry is made from the plan in ``geometry.py``.

Every default below is an ASSUMPTION documented in ADR 007. They are placeholders for the
rule engine (iteration 4) and for the client's own practice.
"""

from __future__ import annotations

import itertools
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
    StructureStyle,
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
    # With a z range (lo, hi) for longitudinals that cover part of the height (ADR 044).
    slots: tuple[tuple[str, float, float, float, float, float], ...] = ()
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
    # Aluminium longitudinal style (ADR 044).
    fill_below_z: float | None = None  # a ring is a full plate below this height (floor)
    flange: tuple[float, float] | None = None  # face plate on the ring's free edge (w, t)
    flange_above_z: float | None = None  # the face plate only above this height
    # Lightening holes in the floor part: (corner radius, flange width, flange thickness,
    # clearance from the shell, clearance from a girder) and the girders' y.
    floor_holes: tuple[float, float, float, float, float] | None = None
    hole_girders: tuple[float, ...] = ()
    # Pillar (tube): y, diameter, wall, bottom z, gap below the deck at the top.
    pillar: tuple[float, float, float, float, float] | None = None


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

    systems = dict(params.systems)
    for z in grid.frames.zones:
        if z.id not in systems:
            longitudinal = z.id == "mid" and d.length_m >= LONGITUDINAL_SYSTEM_MIN_LENGTH_M
            systems[z.id] = (
                StructuralSystem.LONGITUDINAL if longitudinal else StructuralSystem.TRANSVERSE
            )
    style = params.style or (
        StructureStyle.ALUMINIUM_LONGITUDINAL
        if al and all(s is StructuralSystem.LONGITUDINAL for s in systems.values())
        else StructureStyle.CLASSIC
    )
    if style is StructureStyle.ALUMINIUM_LONGITUDINAL:
        return _resolve_aluminium(params, bbox, grid, widest_x, systems)

    shell_t = params.shell_thickness_mm or max(4.0, round((5.5 + 0.04 * d.length_m) * factor))
    deck_t = params.deck_thickness_mm or max(4.0, shell_t - 1)
    bhd_t = params.bulkhead_thickness_mm or max(4.0, shell_t - 1.5)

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
        style=style,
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
        bottom_longitudinal_profile=params.bottom_longitudinal_profile,
        deck_longitudinal_profile=params.deck_longitudinal_profile,
        bottom_thickness_mm=params.bottom_thickness_mm or shell_t,
        bottom_to_z_mm=params.bottom_to_z_mm,
        web_frame_thickness_mm=params.web_frame_thickness_mm or bhd_t,
        web_flange_width_mm=params.web_flange_width_mm or 0.0,
        web_flange_thickness_mm=params.web_flange_thickness_mm,
        web_corner_radius_mm=params.web_corner_radius_mm,
        tank_top_z_mm=params.tank_top_z_mm,
        tank_top_thickness_mm=params.tank_top_thickness_mm,
        tank_top_longitudinal_profile=params.tank_top_longitudinal_profile or "",
        watertight_floor_every=params.watertight_floor_every or 0,
        watertight_floor_thickness_mm=params.watertight_floor_thickness_mm,
        girder_thickness_mm=params.girder_thickness_mm or bhd_t,
        centre_girder_thickness_mm=params.centre_girder_thickness_mm or bhd_t,
        keel_brackets=bool(params.keel_brackets),
        keel_bracket_thickness_mm=params.keel_bracket_thickness_mm,
        deck_girder_y_mm=params.deck_girder_y_mm or [],
        deck_girder_profile=params.deck_girder_profile,
        pillar_every=params.pillar_every or 0,
        pillar_diameter_mm=params.pillar_diameter_mm,
        pillar_wall_mm=params.pillar_wall_mm,
        slot_clearance_mm=(
            params.slot_clearance_mm if params.slot_clearance_mm is not None else 2.0
        ),
        floor_holes=bool(params.floor_holes),
        floor_hole_radius_mm=params.floor_hole_radius_mm,
        hole_flange_width_mm=params.hole_flange_width_mm or 0.0,
        hole_flange_thickness_mm=params.hole_flange_thickness_mm,
        tank_top_details=bool(params.tank_top_details),
        deck_plate_width_mm=params.deck_plate_width_mm or params.plate_width_mm,
    )


# Aluminium longitudinal style (ADR 044). Every value is an ASSUMPTION calibrated on the
# client's reference construction (an aluminium superyacht midship block, B 8.6 m, D 4.0 m),
# with proportions where the value scales with the ship. All are editable parameters.
@dataclass(frozen=True)
class AluDefaults:
    bottom_t: float = 8.0  # bottom and bilge plating
    side_t: float = 6.0
    deck_t: float = 5.0
    bulkhead_t: float = 5.0
    web_t: float = 5.0  # web frames and their floors
    web_h: float = 250.0  # web depth above the tank top
    web_flange: tuple[float, float] = (120.0, 12.0)
    web_corner_r: float = 500.0
    tank_top_frac: float = 0.32  # tank top height / depth (1.29 m at D 4.0 m)
    bottom_to_frac: float = 0.15  # bottom plating up to tank top + this x depth
    tank_top_t: float = 7.0
    tank_top_long: str = "FB 90x8"
    wt_floor_every: int = 4  # web frames between tank boundaries (4.8 m at 1.2 m)
    wt_floor_t: float = 7.0
    girder_t: float = 7.0
    centre_girder_t: float = 8.0
    side_girder_frac: float = 0.155  # side girders at +- this x breadth (1.35 m at B 8.6 m)
    keel_bracket_t: float = 10.0
    deck_girder_frac: float = 0.14  # deck girders at +- this x breadth (1.2 m)
    deck_girder: str = "T 220x5+80x10"
    pillar_every: int = 2
    pillar_d: float = 102.0
    pillar_wall: float = 6.0
    bottom_long: str = "FB 120x12"
    side_long: str = "FB 80x8"
    deck_long: str = "T 50x4+18x4"
    slot_clearance: float = 1.0
    floor_hole_r: float = 150.0
    hole_flange: tuple[float, float] = (60.0, 6.0)
    deck_plate_w: float = 3000.0


ALU = AluDefaults()


def _resolve_aluminium(
    params: GeneratorParams,
    bbox: BoundingBox,
    grid: Grid,
    widest_x: float | None,
    systems: dict[str, StructuralSystem],
) -> GeneratorParams:
    d = dimensions(bbox)
    depth = d.depth_m * 1000
    beam = d.beam_m * 1000
    side_t = params.shell_thickness_mm or ALU.side_t
    tank_top = (
        params.tank_top_z_mm
        if params.tank_top_z_mm is not None
        else bbox.min.z + _round_to(ALU.tank_top_frac * depth, 10)
    )
    side_g = _round_to(ALU.side_girder_frac * beam, 50)
    girder_y = params.girder_y_mm if params.girder_y_mm is not None else [-side_g, 0.0, side_g]
    deck_g = _round_to(ALU.deck_girder_frac * beam, 50)
    bulkheads = params.bulkhead_frames
    if bulkheads is None:
        bulkheads = default_bulkhead_frames(bbox, grid)
    turning = params.turning_frame
    if turning is None:
        x = widest_x if widest_x is not None else (bbox.min.x + bbox.max.x) / 2
        turning = _nearest_frame([(f.number, f.x) for f in gridlib.frames(grid.frames)], x)
    wf_w, wf_t = ALU.web_flange
    hf_w, hf_t = ALU.hole_flange

    def pick(value: object, default: object) -> object:
        return default if value is None else value

    return params.model_copy(
        update={
            "style": StructureStyle.ALUMINIUM_LONGITUDINAL,
            "systems": systems,
            "bulkhead_frames": sorted(set(bulkheads)),
            "girder_y_mm": sorted(girder_y),
            "girder_height_mm": pick(params.girder_height_mm, tank_top - bbox.min.z),
            "web_frame_height_mm": pick(params.web_frame_height_mm, ALU.web_h),
            "frame_profile": params.frame_profile or ALU.side_long,
            "longitudinal_profile": params.longitudinal_profile or ALU.side_long,
            "bottom_longitudinal_profile": params.bottom_longitudinal_profile or ALU.bottom_long,
            "deck_longitudinal_profile": params.deck_longitudinal_profile or ALU.deck_long,
            "shell_thickness_mm": side_t,
            "bottom_thickness_mm": pick(params.bottom_thickness_mm, ALU.bottom_t),
            "bottom_to_z_mm": pick(
                params.bottom_to_z_mm,
                tank_top + _round_to(ALU.bottom_to_frac * depth, 10),
            ),
            "deck_thickness_mm": pick(params.deck_thickness_mm, ALU.deck_t),
            "bulkhead_thickness_mm": pick(params.bulkhead_thickness_mm, ALU.bulkhead_t),
            "web_frame_thickness_mm": pick(params.web_frame_thickness_mm, ALU.web_t),
            "web_flange_width_mm": pick(params.web_flange_width_mm, wf_w),
            "web_flange_thickness_mm": pick(params.web_flange_thickness_mm, wf_t),
            "web_corner_radius_mm": pick(params.web_corner_radius_mm, ALU.web_corner_r),
            "turning_frame": turning,
            "superstructure_material": params.superstructure_material or params.material,
            "floor_height_mm": pick(params.floor_height_mm, tank_top - bbox.min.z),
            "floor_thickness_mm": pick(params.floor_thickness_mm, ALU.web_t),
            "tank_top_z_mm": tank_top,
            "tank_top_thickness_mm": pick(params.tank_top_thickness_mm, ALU.tank_top_t),
            "tank_top_longitudinal_profile": pick(
                params.tank_top_longitudinal_profile, ALU.tank_top_long
            ),
            "watertight_floor_every": pick(params.watertight_floor_every, ALU.wt_floor_every),
            "watertight_floor_thickness_mm": pick(
                params.watertight_floor_thickness_mm, ALU.wt_floor_t
            ),
            "girder_thickness_mm": pick(params.girder_thickness_mm, ALU.girder_t),
            "centre_girder_thickness_mm": pick(
                params.centre_girder_thickness_mm, ALU.centre_girder_t
            ),
            "keel_brackets": pick(params.keel_brackets, True),
            "keel_bracket_thickness_mm": pick(params.keel_bracket_thickness_mm, ALU.keel_bracket_t),
            "deck_girder_y_mm": pick(params.deck_girder_y_mm, [-deck_g, deck_g]),
            "deck_girder_profile": params.deck_girder_profile or ALU.deck_girder,
            "pillar_every": pick(params.pillar_every, ALU.pillar_every),
            "pillar_diameter_mm": pick(params.pillar_diameter_mm, ALU.pillar_d),
            "pillar_wall_mm": pick(params.pillar_wall_mm, ALU.pillar_wall),
            "slot_clearance_mm": pick(params.slot_clearance_mm, ALU.slot_clearance),
            "floor_holes": pick(params.floor_holes, True),
            "floor_hole_radius_mm": pick(params.floor_hole_radius_mm, ALU.floor_hole_r),
            "hole_flange_width_mm": pick(params.hole_flange_width_mm, hf_w),
            "hole_flange_thickness_mm": pick(params.hole_flange_thickness_mm, hf_t),
            "tank_top_details": pick(params.tank_top_details, True),
            "deck_plate_width_mm": pick(params.deck_plate_width_mm, ALU.deck_plate_w),
        }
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
    if params.style is StructureStyle.ALUMINIUM_LONGITUDINAL:
        out = aluminium(out, params, bbox, grid)
    return out


# ---- aluminium longitudinal style (ADR 044) --------------------------------------------

SLOT_GAP_MM = 10.0  # a member ending at a watertight floor stops this far from its plane
KEEL_BRACKET_WIDTH_MM = 290.0  # each side of the centre girder (reference construction)
KEEL_BRACKET_WAIST_MM = 110.0  # narrowest width at mid height (the I shape)
FLOOR_HOLE_SHELL_GAP_MM = 100.0  # lightening holes keep this clear of the bottom longs
FLOOR_HOLE_GIRDER_GAP_MM = 200.0  # and this clear of a girder
MANHOLE_D_MM = 500.0
SLOT_WELD = (20.0, 70.0)  # tank-top slot weld: along x, along y (mm)


def _split_range(x0: float, x1: float, cuts: list[float]) -> list[tuple[float, float]]:
    """(x0, x1) cut at each x in cuts, leaving SLOT_GAP_MM either side."""
    out: list[tuple[float, float]] = []
    a = x0
    for c in sorted(c for c in cuts if x0 < c < x1):
        if c - SLOT_GAP_MM > a:
            out.append((a, c - SLOT_GAP_MM))
        a = c + SLOT_GAP_MM
    if x1 > a:
        out.append((a, x1))
    return out


def aluminium(
    plans: list[MemberPlan], params: GeneratorParams, bbox: BoundingBox, grid: Grid
) -> list[MemberPlan]:
    """Turn the classic plan into the aluminium longitudinal style (ADR 044): web frames as
    continuous rings with a full floor below the tank top, a face plate and flanged
    lightening holes; a tank top with flat bars under it; watertight floors at tank
    boundaries, where bottom longitudinals end; heavier girders with keel brackets; deck
    girders and pillars; separate bottom, side and deck longitudinal profiles."""
    mat = params.material
    tt = params.tank_top_z_mm
    assert tt is not None and params.girder_y_mm is not None
    tt_t = params.tank_top_thickness_mm or 7.0
    depth = bbox.max.z - bbox.min.z
    mid_z = bbox.min.z + 0.5 * depth
    girders = tuple(params.girder_y_mm)
    bottom_prof = profiles.get(params.bottom_longitudinal_profile or "FB 120x12")
    deck_prof = profiles.get(params.deck_longitudinal_profile or "T 50x4+18x4")
    tt_prof = (
        profiles.get(params.tank_top_longitudinal_profile)
        if params.tank_top_longitudinal_profile
        else None
    )
    webs = sorted(
        (p for p in plans if p.kind is MemberKind.WEB_FRAME and p.plane is not None),
        key=lambda p: p.plane.position_mm if p.plane else 0.0,
    )
    every = params.watertight_floor_every or 0
    wt_ids = {w.id for i, w in enumerate(webs) if every and i % every == 0}
    wt_x = [w.plane.position_mm for w in webs if w.id in wt_ids and w.plane]
    bhd_x = [
        p.plane.position_mm for p in plans if p.kind is MemberKind.BULKHEAD and p.plane is not None
    ]
    boundaries = sorted(wt_x + bhd_x)
    lo_x, hi_x = bbox.min.x + END_MARGIN_MM, bbox.max.x - END_MARGIN_MM
    half = (bbox.max.y - bbox.min.y) / 2
    lt = grid.longitudinals
    tt_longs = (
        [
            y
            for y in gridlib.plane_positions(-0.8 * half, 0.8 * half, lt.y_spacing_mm)
            if all(abs(y - g) > 100 for g in girders)
        ]
        if tt_prof is not None
        else []
    )
    clearance = params.slot_clearance_mm if params.slot_clearance_mm is not None else 1.0

    def girder_cuts(x: float) -> tuple[tuple[float, float, float, float, float, float], ...]:
        # Floors are intercostal: cut where a girder passes (girder thickness + clearance).
        cuts = []
        for g in girders:
            t = params.centre_girder_thickness_mm if abs(g) < 1 else params.girder_thickness_mm
            hw = (t or 8.0) / 2 + clearance
            cuts.append((x - 50, x + 50, g - hw, g + hw, -_BIG_Z, tt - tt_t))
        if tt_prof is not None:
            h = tt_prof.height_mm + 2 * clearance
            for y in tt_longs:
                hw = tt_prof.web_thickness_mm / 2 + clearance
                cuts.append((x - 50, x + 50, y - hw, y + hw, tt - tt_t - h, tt - tt_t + 1))
        return tuple(cuts)

    out: list[MemberPlan] = []
    for p in plans:
        if p.kind is MemberKind.WEB_FRAME and p.plane is not None:
            x = p.plane.position_mm
            ring = replace(
                p,
                thickness_mm=params.web_frame_thickness_mm,
                corner_radius_mm=params.web_corner_radius_mm,
                flange=(
                    (params.web_flange_width_mm, params.web_flange_thickness_mm or 10.0)
                    if params.web_flange_width_mm
                    else None
                ),
                flange_above_z=tt,
            )
            if p.id in wt_ids:
                out.append(replace(ring, z_min=tt))
                out.append(
                    MemberPlan(
                        id=f"wtfloor:{p.frame}",
                        kind=MemberKind.FLOOR,
                        name=f"Watertight floor Fr {p.frame}",
                        material=mat,
                        plane=p.plane,
                        zone_id=p.zone_id,
                        frame=p.frame,
                        thickness_mm=params.watertight_floor_thickness_mm,
                        z_max=tt - tt_t,
                    )
                )
            else:
                out.append(
                    replace(
                        ring,
                        fill_below_z=tt - tt_t,
                        cuts=girder_cuts(x),
                        floor_holes=(
                            (
                                params.floor_hole_radius_mm or 150.0,
                                params.hole_flange_width_mm or 0.0,
                                params.hole_flange_thickness_mm or 6.0,
                                bottom_prof.height_mm + FLOOR_HOLE_SHELL_GAP_MM,
                                FLOOR_HOLE_GIRDER_GAP_MM,
                            )
                            if params.floor_holes
                            else None
                        ),
                        hole_girders=girders,
                    )
                )
            continue
        if p.kind is MemberKind.LONGITUDINAL and p.plane is not None and p.x_range:
            if p.plane.axis is PlaneAxis.Y:
                # Bottom part ends at watertight floors and bulkheads; the deck part runs on.
                for k, (a, b) in enumerate(_split_range(*p.x_range, boundaries)):
                    out.append(
                        replace(
                            p,
                            id=f"{p.id}:b{k}" if k else f"{p.id}:b",
                            name=p.name.replace("Longitudinal", "Bottom longitudinal"),
                            profile=bottom_prof,
                            ring_depth_mm=bottom_prof.height_mm,
                            x_range=(a, b),
                            z_max=min(mid_z, tt - tt_t - 20),
                        )
                    )
                # Deck part: ends at bulkheads (no watertight penetrations without collars;
                # the reference has end brackets there).
                for k, (a, b) in enumerate(_split_range(*p.x_range, bhd_x)):
                    out.append(
                        replace(
                            p,
                            id=f"{p.id}:d{k}" if k else f"{p.id}:d",
                            name=p.name.replace("Longitudinal", "Deck longitudinal"),
                            profile=deck_prof,
                            ring_depth_mm=deck_prof.height_mm,
                            x_range=(a, b),
                            z_min=mid_z,
                        )
                    )
                continue
            # Side longitudinals: above the tank top only, ending at bulkheads.
            if p.plane.position_mm < tt + 200:
                continue
            for k, (a, b) in enumerate(_split_range(*p.x_range, bhd_x)):
                out.append(replace(p, id=f"{p.id}:{k}" if k else p.id, x_range=(a, b)))
            continue
        if p.kind is MemberKind.GIRDER and p.plane is not None:
            # Bottom girders end at watertight floors and bulkheads, like the reference.
            centre = abs(p.plane.position_mm) < 1
            for k, (a, b) in enumerate(_split_range(lo_x, hi_x, boundaries)):
                out.append(
                    replace(
                        p,
                        id=f"{p.id}:{k}" if k else p.id,
                        thickness_mm=(
                            params.centre_girder_thickness_mm
                            if centre
                            else params.girder_thickness_mm
                        ),
                        x_range=(a, b),
                        z_max=tt - tt_t,
                    )
                )
            continue
        out.append(p)

    # Tank top and the flat bars under it.
    tank_top_cuts: list[tuple[float, float, float, float, float]] = []
    web_x = [w.plane.position_mm for w in webs if w.plane]
    if params.tank_top_details:
        # Slot welds sit midway between the stiffeners under the tank top, so the web
        # can be welded through the plate between them.
        under = sorted({*girders, *tt_longs})
        mids = [(a + b) / 2 for a, b in itertools.pairwise(under) if b - a >= 2 * SLOT_WELD[1]]
        for x in web_x:
            for y in mids:
                tank_top_cuts.append((x, y, SLOT_WELD[0], SLOT_WELD[1], SLOT_WELD[0] / 2))
        side_g = max((abs(g) for g in girders), default=0.0)
        for i, (a, b) in enumerate(itertools.pairwise(web_x)):
            if i % 2 or side_g < MANHOLE_D_MM + 200:
                continue
            for y in (side_g / 2, -side_g / 2):
                d = MANHOLE_D_MM
                tank_top_cuts.append(((a + b) / 2, y, d, d, d / 2))
    out.append(
        MemberPlan(
            id="tanktop",
            kind=MemberKind.TANK_TOP,
            name="Tank top",
            material=mat,
            plane=MemberPlane(axis=PlaneAxis.Z, position_mm=tt),
            thickness_mm=tt_t,
            x_range=(lo_x, hi_x),
            cutouts=tuple(tank_top_cuts),
        )
    )
    if tt_prof is not None:
        for y in tt_longs:
            for k, (a, b) in enumerate(_split_range(lo_x, hi_x, boundaries)):
                out.append(
                    MemberPlan(
                        id=f"ttlong:{round(y)}:{k}",
                        kind=MemberKind.LONGITUDINAL,
                        name=f"Tank top longitudinal y {round(y)}",
                        material=mat,
                        plane=MemberPlane(axis=PlaneAxis.Y, position_mm=y),
                        thickness_mm=tt_prof.web_thickness_mm,
                        web_height_mm=tt_prof.height_mm,
                        x_range=(a, b),
                        z_min=tt - tt_t - tt_prof.height_mm,
                        z_max=tt - tt_t,
                    )
                )

    # Keel brackets on both sides of the centre girder, on the frames between web frames.
    taken = {p.frame for p in plans if p.kind in (MemberKind.WEB_FRAME, MemberKind.BULKHEAD)}
    if params.keel_brackets and any(abs(g) < 1 for g in girders):
        cg = (params.centre_girder_thickness_mm or 8.0) / 2
        h = tt - tt_t - bbox.min.z
        for fr in gridlib.frames(grid.frames):
            if fr.number in taken or not lo_x < fr.x < hi_x:
                continue
            for sign, tag in ((1, "p"), (-1, "s")):
                y0, y1 = sorted((sign * cg, sign * KEEL_BRACKET_WIDTH_MM))
                cut_w = 2 * (KEEL_BRACKET_WIDTH_MM - KEEL_BRACKET_WAIST_MM)
                out.append(
                    MemberPlan(
                        id=f"keelbkt:{fr.number}:{tag}",
                        kind=MemberKind.BRACKET,
                        name=f"Keel bracket Fr {fr.number} {'PS' if sign > 0 else 'SB'}",
                        material=mat,
                        plane=MemberPlane(axis=PlaneAxis.X, position_mm=fr.x),
                        zone_id=fr.zone_id,
                        frame=fr.number,
                        thickness_mm=params.keel_bracket_thickness_mm,
                        y_range=(y0, y1),
                        z_max=tt - tt_t,
                        cutouts=(
                            (
                                sign * KEEL_BRACKET_WIDTH_MM,
                                bbox.min.z + 0.55 * h,
                                cut_w,
                                0.5 * h,
                                min(0.2 * h, cut_w / 2),
                            ),
                        ),
                    )
                )

    # Deck girders (intercostal between web frames) and pillars under them.
    if params.deck_girder_y_mm:
        prof = profiles.get(params.deck_girder_profile or "T 220x5+80x10")
        t_ring = params.web_frame_thickness_mm or 5.0
        for y in params.deck_girder_y_mm:
            out.append(
                MemberPlan(
                    id=f"dgirder:{round(y)}",
                    kind=MemberKind.GIRDER,
                    name=f"Deck girder y {round(y)}",
                    material=mat,
                    plane=MemberPlane(axis=PlaneAxis.Y, position_mm=y),
                    profile=prof,
                    ring_depth_mm=prof.height_mm,
                    web_height_mm=prof.height_mm,
                    x_range=(lo_x, hi_x),
                    z_min=mid_z,
                    cuts=tuple(
                        (
                            x - t_ring - clearance,
                            x + t_ring + clearance,
                            y - 200,
                            y + 200,
                            mid_z,
                            bbox.max.z + 1,
                        )
                        for x in web_x
                    ),
                )
            )
            if not params.pillar_every:
                continue
            for i, w in enumerate(webs):
                if i % params.pillar_every or w.plane is None:
                    continue
                out.append(
                    MemberPlan(
                        id=f"pillar:{w.frame}:{round(y)}",
                        kind=MemberKind.PILLAR,
                        name=f"Pillar Fr {w.frame} y {round(y)}",
                        material=mat,
                        plane=w.plane,
                        zone_id=w.zone_id,
                        frame=w.frame,
                        thickness_mm=params.pillar_wall_mm,
                        pillar=(
                            y,
                            params.pillar_diameter_mm or 102.0,
                            params.pillar_wall_mm or 6.0,
                            tt,
                            prof.height_mm
                            + (prof.flange_thickness_mm or 0.0)
                            + (params.deck_thickness_mm or 5.0),
                        ),
                    )
                )
    return out


_BIG_Z = 1e7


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
