"""Keel data model.

Iteration 0: shell import. Iteration 1: grid (frame table, longitudinal planes, zones) and
the first typed operations. Members and rules follow and hang off :class:`Vessel`
(see docs/VISION.md section 4).

Conventions (ADR 004):
- Internal length unit is millimetre (OCCT default). Areas in m2 and volumes in m3 are
  reported for readability and are labelled as such.
- Ship axes: x forward, y to port, z up.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "0.8.0"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class Vec3(_Model):
    x: float
    y: float
    z: float


class BoundingBox(_Model):
    """Axis-aligned bounding box in millimetres, ship axes."""

    min: Vec3
    max: Vec3


class HullFormat(StrEnum):
    STEP = "step"
    IGES = "iges"


class ShellIssue(_Model):
    severity: Literal["info", "warning", "error"]
    code: str = Field(description="Stable machine-readable code, e.g. 'open_shell'.")
    message: str


class ShellStats(_Model):
    face_count: int
    shell_count: int
    solid_count: int
    surface_area_m2: float
    closed: bool = Field(description="True if every shell in the import is closed (watertight).")
    volume_m3: float | None = Field(
        default=None, description="Enclosed volume, only when the shell is closed."
    )


class ShellPartKind(StrEnum):
    HULL = "hull"
    DECK = "deck"


class ShellPart(_Model):
    """Faces of the shell grouped by role. ASSUMPTION: role is guessed from geometry
    (near-horizontal, upward-facing faces in the upper half are deck), see ADR 006."""

    kind: ShellPartKind
    face_count: int
    area_m2: float


class Shell(_Model):
    """The imported hull/deck/superstructure surfaces. Read-only after import."""

    id: str
    filename: str
    format: HullFormat
    imported_at: datetime
    bbox: BoundingBox
    stats: ShellStats
    issues: list[ShellIssue] = Field(default_factory=list)
    parts: list[ShellPart] = Field(default_factory=list)
    mesh_url: str = Field(description="URL of the binary glTF tessellation (metres, Y-up).")
    tessellation_ms: float
    import_ms: float


class Zone(_Model):
    """A range of frames with one frame spacing, e.g. 'Middenschip', Fr 31 to Fr 123.

    Frame f sits at x = sum of the spacings from frame 0 to f; frame 0 is at x = 0 (the
    model's zero point, usually the aft perpendicular). Zone boundaries are always on a frame.
    """

    id: str
    name: str
    from_frame: int
    to_frame: int = Field(description="Last frame of the zone (inclusive boundary).")
    frame_spacing_mm: float = Field(gt=0)


class FrameTable(_Model):
    """Zones ordered aft to fore, contiguous: zone[i].to_frame == zone[i+1].from_frame."""

    zones: list[Zone]


class LongitudinalTable(_Model):
    """Longitudinal reference planes, as constant spacings from the centreline and baseline.

    ASSUMPTION (iteration 1): longitudinals are planes y = k*s (incl. the centreline) and
    z = k*s. Girth-based spacing along the shell follows with the generator (iteration 2).
    """

    y_spacing_mm: float | None = Field(default=None, gt=0, description="Vertical planes.")
    z_spacing_mm: float | None = Field(default=None, gt=0, description="Horizontal planes.")


class Grid(_Model):
    frames: FrameTable
    longitudinals: LongitudinalTable


class Frame(_Model):
    number: int
    x: float
    zone_id: str


class GridLineKind(StrEnum):
    FRAME = "frame"
    BUTTOCK = "buttock"  # plane y = const
    WATERLINE = "waterline"  # plane z = const


class GridLine(_Model):
    """Intersection of one grid plane with the shell, as polylines in mm (ship axes)."""

    kind: GridLineKind
    label: str = Field(description="e.g. 'Fr 42', 'y 1800', 'z 2400'.")
    position_mm: float
    zone_boundary: bool = False
    polylines: list[list[float]] = Field(
        description="Each polyline is a flat list x0, y0, z0, x1, y1, z1, ... in mm."
    )


class GridView(_Model):
    """A grid plus everything derived from it for display."""

    shell_id: str
    grid: Grid
    frames: list[Frame]
    lines: list[GridLine]
    compute_ms: float
    history: History | None = None


class SetFrameSpacing(_Model):
    """Change the frame spacing of one zone. The zone keeps its length as closely as a
    whole number of frames allows; frames further from frame 0 are renumbered."""

    kind: Literal["set_frame_spacing"] = "set_frame_spacing"
    zone_id: str
    spacing_mm: float = Field(ge=100, le=5000)


class SetLongitudinalSpacing(_Model):
    kind: Literal["set_longitudinal_spacing"] = "set_longitudinal_spacing"
    y_spacing_mm: float | None = Field(default=None, ge=100, le=20000)
    z_spacing_mm: float | None = Field(default=None, ge=100, le=20000)


class ResetGrid(_Model):
    """Replace the grid by the default derived from the shell size."""

    kind: Literal["reset_grid"] = "reset_grid"


GridOperation = Annotated[
    SetFrameSpacing | SetLongitudinalSpacing | ResetGrid, Field(discriminator="kind")
]


class Material(StrEnum):
    STEEL = "steel"
    ALUMINIUM = "aluminium"


class StructuralSystem(StrEnum):
    TRANSVERSE = "transverse"  # ordinary frames on every frame, web frames every n
    LONGITUDINAL = "longitudinal"  # longitudinals, web frames every n, no ordinary frames


class StructureStyle(StrEnum):
    """Set of defaults the generator follows (ADR 044)."""

    CLASSIC = "classic"  # steel practice: frames with brackets, floors on every frame
    ALUMINIUM_LONGITUDINAL = "aluminium_longitudinal"  # aluminium yacht practice (ADR 044)


class ConnectionType(StrEnum):
    """How an ordinary frame joins the deck beam (deck joint) or the floor (bottom joint),
    ADR 022."""

    BRACKET = "bracket"  # separate members joined by a knee plate
    CONTINUOUS = "continuous"  # one continuous ring, as a web frame
    DIRECT = "direct"  # separate members, butt-welded, no bracket


class Joint(StrEnum):
    DECK = "deck"  # frame to deck beam
    BOTTOM = "bottom"  # frame to floor / tank top


class ConnectionRange(_Model):
    """Another connection type for frames from_frame..to_frame (inclusive) at one joint."""

    joint: Joint
    type: ConnectionType
    from_frame: int
    to_frame: int


class ProfileType(StrEnum):
    HP = "HP"  # bulb flat
    L = "L"  # angle
    T = "T"  # tee (fabricated)
    FB = "FB"  # flat bar


class Profile(_Model):
    """A stiffener cross-section. Dimensions in mm."""

    designation: str = Field(description="e.g. 'HP 160x8', 'L 150x90x10', 'FB 100x8'.")
    type: ProfileType
    height_mm: float
    web_thickness_mm: float
    flange_width_mm: float | None = None
    flange_thickness_mm: float | None = None


class MemberKind(StrEnum):
    SHELL_PLATE = "shell_plate"
    DECK_PLATE = "deck_plate"
    BULKHEAD = "bulkhead"
    FRAME = "frame"  # ordinary transverse frame incl. its deck beam
    WEB_FRAME = "web_frame"  # deep transverse ring
    LONGITUDINAL = "longitudinal"  # stiffener along the shell or deck
    GIRDER = "girder"  # bottom girder (centre or side)
    WALL_PLATE = "wall_plate"  # deckhouse wall plating
    DECK_BEAM = "deck_beam"  # transverse beam under a deckhouse deck
    STIFFENER = "stiffener"  # deckhouse wall stiffener
    FLOOR = "floor"  # plate floor: bottom part of a frame ring, up to the tank top (ADR 022)
    BRACKET = "bracket"  # knee plate joining two members, e.g. frame to deck beam (ADR 022)
    TANK_TOP = "tank_top"  # inner bottom plating of the double bottom (ADR 044)
    PILLAR = "pillar"  # tube pillar between tank top and a deck girder (ADR 044)


class PlaneAxis(StrEnum):
    X = "x"
    Y = "y"
    Z = "z"


class MemberPlane(_Model):
    """Molded plane of a planar member: coordinate[axis] == position_mm."""

    axis: PlaneAxis
    position_mm: float


class DetailKind(StrEnum):
    """Kinds of detail the detailing pass and hand cut-outs make (ADR 040, ADR 042)."""

    SLOT = "slot"  # opening where a longitudinal passes through a transverse member
    COLLAR = "collar"  # collar plate closing a slot in a watertight member
    SCALLOP = "scallop"  # weld scallop at the shell
    DRAIN = "drain"  # drain hole at the shell
    CUTOUT = "cutout"  # cut-out sketched by hand on the member's plane
    LIGHTENING = "lightening"  # flanged lightening hole in a floor (ADR 044)
    MANHOLE = "manhole"  # manhole in the tank top (ADR 044)
    SLOT_WELD = "slot_weld"  # slot weld in the tank top above a floor (ADR 044)


class DetailMark(_Model):
    """Where a detail sits, so the client can show it as a symbol at screen size (ADR 042)."""

    kind: DetailKind
    x_mm: float
    y_mm: float
    z_mm: float


class Cutout(_Model):
    """A cut-out sketched on a planar member's plane (ADR 042): a rectangle with rounded
    corners, centred at (u, v) in the plane. On an x plane u = y and v = z, on a y plane
    u = x and v = z, on a z plane u = x and v = y. A circle is a square with radius = half
    its width."""

    u_mm: float
    v_mm: float
    width_mm: float = Field(gt=0, le=20000)
    height_mm: float = Field(gt=0, le=20000)
    radius_mm: float = Field(default=0.0, ge=0, le=10000)


class MemberSource(StrEnum):
    GENERATED = "generated"
    MANUAL = "manual"


class Member(_Model):
    """One structural member. Geometry is derived from (shell, grid, parameters).

    Plates carry a thickness, profiles a section. Web frames and girders are plates with a
    web height (their depth measured from the shell).
    """

    id: str = Field(description="Stable id, e.g. 'frame:42', 'long:y:1300', 'bhd:12'.")
    kind: MemberKind
    name: str
    material: Material
    zone_id: str | None = None
    frame: int | None = None
    plane: MemberPlane | None = None
    thickness_mm: float | None = None
    web_height_mm: float | None = None
    profile: Profile | None = None
    body: str | None = Field(
        default=None, description="Id of the body (solid) the member belongs to, e.g. 'hull'."
    )
    area_m2: float | None = Field(default=None, description="Molded area of the member face.")
    volume_m3: float | None = Field(default=None, description="Volume of the member solid.")
    source: MemberSource = MemberSource.GENERATED
    overridden: list[str] = Field(
        default_factory=list, description="Fields set by hand that override the generator."
    )
    arm_mm: float | None = Field(default=None, description="Bracket arm length (brackets).")
    hole_diameter_mm: float | None = Field(default=None, description="Lightening holes.")
    hole_spacing_mm: float | None = None
    corner_radius_mm: float | None = Field(
        default=None, description="Web frames: radius of the inner corners."
    )
    snipe_angle_deg: float | None = Field(default=None, description="Stiffeners: end snipe.")
    snipe_toe_mm: float | None = None
    deck_connection: ConnectionType | None = Field(
        default=None, description="Frames: how the frame joins the deck beam (ADR 022)."
    )
    bottom_connection: ConnectionType | None = Field(
        default=None, description="Frames: how the frame joins the floor (ADR 022)."
    )
    mesh_key: str | None = Field(
        default=None,
        description="Name of this member's mesh; it changes when its geometry changes. "
        "The client fetches only meshes it does not have yet.",
    )
    cutouts: list[Cutout] = Field(default_factory=list, description="Hand cut-outs (ADR 042).")
    marks: list[DetailMark] = Field(
        default_factory=list, description="Details in this member, for symbols (ADR 042)."
    )


class PlatingSide(StrEnum):
    """Which side of the model surface the shell and deck plating lies on (ADR 010)."""

    INSIDE = "inside"  # model = outer side of the plating (client practice, the default)
    OUTSIDE = "outside"  # model = inner side of the plating (moulded line of steel ships)


class GeneratorParams(_Model):
    """The ~10 parameters the deterministic generator needs. None = derive a default.

    ASSUMPTIONS for all defaults are listed in ADR 007.
    """

    material: Material = Material.STEEL
    style: StructureStyle | None = Field(
        default=None,
        description="Set of defaults (ADR 044). None = aluminium with longitudinal framing in "
        "every zone gives 'aluminium_longitudinal', anything else 'classic'.",
    )
    systems: dict[str, StructuralSystem] = Field(
        default_factory=dict, description="Structural system per zone id; missing = default."
    )
    web_frame_every: int = Field(default=4, ge=1, le=20)
    bulkhead_frames: list[int] | None = None
    girder_y_mm: list[float] | None = Field(
        default=None, description="Bottom girders incl. centre girder (y = 0)."
    )
    girder_height_mm: float | None = Field(default=None, gt=0)
    web_frame_height_mm: float | None = Field(default=None, gt=0)
    frame_profile: str | None = Field(default=None, description="Catalogue designation.")
    longitudinal_profile: str | None = Field(
        default=None, description="Side longitudinals; also bottom and deck unless set."
    )
    bottom_longitudinal_profile: str | None = None
    deck_longitudinal_profile: str | None = None
    shell_thickness_mm: float | None = Field(
        default=None, gt=0, description="Side shell; also the bottom unless that is set."
    )
    bottom_thickness_mm: float | None = Field(
        default=None, gt=0, description="Bottom and bilge plating, up to bottom_to_z_mm."
    )
    bottom_to_z_mm: float | None = Field(
        default=None, description="Height up to which the shell gets the bottom thickness."
    )
    deck_thickness_mm: float | None = Field(default=None, gt=0)
    bulkhead_thickness_mm: float | None = Field(default=None, gt=0)
    web_frame_thickness_mm: float | None = Field(
        default=None, gt=0, description="Web frames (rings). None = bulkhead thickness."
    )
    web_flange_width_mm: float | None = Field(
        default=None, ge=0, description="Face plate on the free edge of web frames; 0 = none."
    )
    web_flange_thickness_mm: float | None = Field(default=None, gt=0)
    web_corner_radius_mm: float | None = Field(
        default=None, ge=0, description="Radius of the inner corners of web frame rings."
    )
    # Double bottom (ADR 044).
    tank_top_z_mm: float | None = Field(
        default=None,
        description="Height of the tank top (inner bottom). None = the style's default; the "
        "classic style has no tank top plate.",
    )
    tank_top_thickness_mm: float | None = Field(default=None, gt=0)
    tank_top_longitudinal_profile: str | None = Field(
        default=None, description="Flat bars under the tank top. Empty string = none."
    )
    watertight_floor_every: int | None = Field(
        default=None,
        ge=0,
        description="A watertight floor every n web frames (tank boundaries); 0 = none.",
    )
    watertight_floor_thickness_mm: float | None = Field(default=None, gt=0)
    girder_thickness_mm: float | None = Field(default=None, gt=0, description="Side girders.")
    centre_girder_thickness_mm: float | None = Field(default=None, gt=0)
    keel_brackets: bool | None = Field(
        default=None, description="Brackets on both sides of the centre girder between webs."
    )
    keel_bracket_thickness_mm: float | None = Field(default=None, gt=0)
    # Deck girders and pillars (ADR 044).
    deck_girder_y_mm: list[float] | None = Field(
        default=None, description="Longitudinal deck girders; empty list = none."
    )
    deck_girder_profile: str | None = None
    pillar_every: int | None = Field(
        default=None, ge=0, description="A pillar under each deck girder every n web frames."
    )
    pillar_diameter_mm: float | None = Field(default=None, gt=0)
    pillar_wall_mm: float | None = Field(default=None, gt=0)
    plating_side: PlatingSide = PlatingSide.INSIDE
    turning_frame: int | None = Field(
        default=None,
        description="Keerspant: transverse members take their thickness towards this frame, "
        "members on it are centred. None = the frame at the widest section of the hull.",
    )
    superstructure_material: Material | None = Field(
        default=None, description="Material of the deckhouses. None = same as the hull."
    )
    # Frame connections (ADR 022). Defaults follow MGN 628 Part 4 (4.4.1,
    # 4.8.4, 4.12.1): plate floors at every frame, frames bracketed to beams and floors.
    deck_connection: ConnectionType = ConnectionType.BRACKET
    bottom_connection: ConnectionType = ConnectionType.BRACKET
    connection_ranges: list[ConnectionRange] = Field(default_factory=list)
    bracket_arm_factor: float = Field(
        default=2.5,
        ge=1.0,
        le=6.0,
        description="Bracket arm length as a multiple of the frame profile height. Rule "
        "minimum is 2x (ICS large yachts 612.3); 2.5x is our ASSUMPTION.",
    )
    floor_height_mm: float | None = Field(
        default=None, gt=0, description="Height of the plate floors. None = girder height."
    )
    floor_thickness_mm: float | None = Field(default=None, gt=0)
    # Detailing (ADR 040). ASSUMPTION: defaults after common yard practice, editable.
    slots: bool = Field(
        default=True,
        description="Slots in frames, web frames and floors where longitudinals pass through.",
    )
    drain_hole_radius_mm: float = Field(
        default=50.0, ge=0, description="Semicircular drain holes in floors at the shell; 0 = none."
    )
    scallop_radius_mm: float = Field(
        default=35.0, ge=0, description="Weld scallops in floors where a girder meets the shell."
    )
    slot_clearance_mm: float | None = Field(
        default=None, ge=0, description="Slot clearance per side of a passing longitudinal."
    )
    floor_holes: bool | None = Field(
        default=None,
        description="Lightening holes between girders in the floors of web frames (ADR 044).",
    )
    floor_hole_radius_mm: float | None = Field(default=None, ge=0)
    hole_flange_width_mm: float | None = Field(
        default=None, ge=0, description="Flange around floor lightening holes; 0 = none."
    )
    hole_flange_thickness_mm: float | None = Field(default=None, gt=0)
    tank_top_details: bool | None = Field(
        default=None, description="Manholes and slot welds in the tank top (ADR 044)."
    )
    collars: bool = Field(
        default=False,
        description="Watertight bulkheads get a slot with a collar plate where a longitudinal "
        "passes through (ADR 042). Off = the longitudinal is cut at the bulkhead.",
    )
    collar_lap_mm: float | None = Field(
        default=None,
        gt=0,
        description="Overlap of a collar plate onto the bulkhead around the slot. None = "
        "3x the collar thickness, at most 50 mm (IACS CSR Pt 1 Ch 12 Sec 3 4.1.3, ADR 043).",
    )
    collar_thickness_mm: float | None = Field(
        default=None,
        gt=0,
        description="Collar plate thickness. None = the bulkhead's own thickness "
        "(ASSUMPTION, common yard practice, ADR 043).",
    )
    # Production (ADR 041). ASSUMPTION: common mill plate and block sizes, editable.
    plate_length_mm: float = Field(default=6000.0, ge=1000, description="Longest plate.")
    plate_width_mm: float = Field(default=2000.0, ge=500, description="Widest plate (strake).")
    deck_plate_width_mm: float | None = Field(
        default=None, ge=500, description="Widest deck plate. None = the style's default."
    )
    block_length_mm: float = Field(default=12000.0, ge=2000, description="Longest block.")
    split_oversize: bool = Field(
        default=False,
        description="Split plates wider than the plate width into equal strips (ADR 042).",
    )


class BodyKind(StrEnum):
    HULL = "hull"  # the largest solid: hull shell and main deck
    DECKHOUSE = "deckhouse"  # every other solid


class Body(_Model):
    """A solid of the skin model, recognised as hull or deckhouse (ADR 017)."""

    id: str = Field(description="'hull', or 'house1', 'house2' ... from low to high.")
    name: str
    kind: BodyKind
    label: str | None = Field(default=None, description="Name of the solid in the file.")
    material: Material
    bbox: BoundingBox


class ReferenceKind(StrEnum):
    BASELINE = "baseline"
    TANK_TOP = "tank_top"
    MAIN_DECK = "main_deck"
    HOUSE_FLOOR = "house_floor"
    HOUSE_DECK = "house_deck"


class ReferencePlane(_Model):
    """A horizontal reference plane recognised from the skin model (ADR 017)."""

    id: str
    name: str
    kind: ReferenceKind
    z_mm: float
    body: str | None = None


class Structure(_Model):
    """Generated structure for one shell, with the parameters it came from."""

    shell_id: str
    params: GeneratorParams
    resolved: GeneratorParams = Field(description="params with every default filled in.")
    members: list[Member]
    mesh_url: str = Field(description="Binary glTF, one node per member (node name = id).")
    compute_ms: float
    issues: list[ShellIssue] = Field(default_factory=list)
    deleted: list[str] = Field(
        default_factory=list, description="Generated member ids removed by hand (restorable)."
    )
    state_key: str = Field(description="Operation-log state this structure was generated for.")
    bodies: list[Body] = Field(default_factory=list)
    references: list[ReferencePlane] = Field(default_factory=list)
    templates: list[MemberTemplate] = Field(default_factory=list)
    open_penetrations: int = Field(
        default=0,
        description="Longitudinals passing a watertight bulkhead without a collar (ADR 042).",
    )
    production_ready: bool = Field(
        default=False,
        description="The last change in the log marks this state as production ready.",
    )


class PlatePiece(_Model):
    """One plate of the shell or deck after plate splitting (ADR 041)."""

    id: str = Field(description="e.g. 'K-3' (strake K, plate 3 from aft).")
    part: Literal["shell", "deck"]
    strake: str
    x0_mm: float
    x1_mm: float
    area_m2: float
    length_mm: float
    width_mm: float = Field(description="Mean width: area / length.")
    block: str


class BlockDivision(_Model):
    """A block: a length of the ship between two block butts (ADR 041)."""

    id: str
    name: str
    from_frame: int | None = None
    to_frame: int | None = None
    x0_mm: float
    x1_mm: float


class Production(_Model):
    """Plate splitting and block division of the current structure, in 3D (ADR 041)."""

    shell_id: str
    state_key: str
    butts_x_mm: list[float] = Field(description="Plate butts (transverse joints).")
    blocks: list[BlockDivision]
    plates: list[PlatePiece]
    seams: list[list[float]] = Field(
        description="Seam and butt lines as flat polylines x0,y0,z0,x1,y1,z1,... (mm)."
    )
    block_lines: list[list[float]] = Field(
        default_factory=list, description="Block butts drawn on the hull, as seams."
    )
    oversize: list[str] = Field(
        default_factory=list, description="Plates larger than the plate size, by id."
    )
    compute_ms: float


class StructureProgress(_Model):
    """Answer while the structure is still being generated (HTTP 202, ADR 028): poll again."""

    status: Literal["generating"] = "generating"
    done: int = Field(description="Members built so far.")
    total: int = Field(description="Members to build; 0 while planning.")


class SetGeneratorParams(_Model):
    """Replace the generator parameters (None fields fall back to defaults)."""

    kind: Literal["set_generator_params"] = "set_generator_params"
    params: GeneratorParams


class MemberOverride(_Model):
    """Hand changes to one member. They are kept by member id, so they survive a regeneration
    (e.g. a new frame spacing). ``frame`` moves a transverse member to another frame and
    ``offset_mm`` places it off the frame (it still follows the frame); ``position_mm``
    moves a longitudinal member's plane."""

    frame: int | None = None
    offset_mm: float | None = Field(
        default=None, ge=-5000, le=5000, description="Transverse: distance from its frame."
    )
    position_mm: float | None = None
    thickness_mm: float | None = Field(default=None, gt=0, le=200)
    web_height_mm: float | None = Field(default=None, gt=0, le=5000)
    profile: str | None = Field(default=None, description="Catalogue designation.")
    material: Material | None = None
    # Deep edits of one member (ADR 023).
    arm_mm: float | None = Field(
        default=None, ge=50, le=3000, description="Brackets: arm length of this bracket."
    )
    deck_connection: ConnectionType | None = Field(
        default=None, description="Frames: connection to the deck beam, wins over ranges."
    )
    bottom_connection: ConnectionType | None = Field(
        default=None, description="Frames: connection to the floor, wins over ranges."
    )
    hole_diameter_mm: float | None = Field(
        default=None,
        ge=0,
        le=2000,
        description="Floors and web frames: lightening holes of this diameter; 0 = none.",
    )
    hole_spacing_mm: float | None = Field(
        default=None, gt=0, le=10000, description="Centre distance; None = 2.5 x diameter."
    )
    corner_radius_mm: float | None = Field(
        default=None, ge=0, le=5000, description="Web frames: inner corner radius; 0 = sharp."
    )
    snipe_angle_deg: float | None = Field(
        default=None,
        ge=0,
        le=75,
        description="Stiffeners: snipe both free ends at this angle to the shell; 0 = square.",
    )
    snipe_toe_mm: float | None = Field(
        default=None, ge=0, le=200, description="Height of the snipe toe; None = 15 mm."
    )
    cutouts: list[Cutout] | None = Field(
        default=None, max_length=50, description="Hand cut-outs; replaces the member's list."
    )


class OverrideMember(_Model):
    kind: Literal["override_member"] = "override_member"
    member_id: str
    changes: MemberOverride


class OverrideMembers(_Model):
    """The same hand changes to several selected members in one step (ADR 031)."""

    kind: Literal["override_members"] = "override_members"
    member_ids: list[str] = Field(min_length=1)
    changes: MemberOverride


class OverrideKind(_Model):
    """Hand changes to every member of one kind at once, e.g. all web frames 1200 mm high
    (ADR 030). Kept per kind (and body), so members generated later get them too. A later
    change to one member wins over it; it wins over earlier changes to single members.
    Place fields (frame, offset_mm, position_mm) are not allowed."""

    kind: Literal["override_kind"] = "override_kind"
    member_kind: MemberKind
    body: str | None = Field(default=None, description="'hull', 'house1'...; None = all.")
    changes: MemberOverride


class CopyMemberEdits(_Model):
    """Copy one member's hand changes (not its place) to other members (ADR 025)."""

    kind: Literal["copy_member_edits"] = "copy_member_edits"
    member_id: str
    targets: list[str] = Field(min_length=1)


class SaveTemplate(_Model):
    """Save one member's hand changes (not its place) as a named template (ADR 025)."""

    kind: Literal["save_template"] = "save_template"
    name: str = Field(min_length=1, max_length=60)
    member_id: str
    member_kind: MemberKind


class ApplyTemplate(_Model):
    kind: Literal["apply_template"] = "apply_template"
    name: str
    targets: list[str] = Field(min_length=1)


class MemberTemplate(_Model):
    """Named set of member changes, e.g. a frame detail to reuse."""

    name: str
    member_kind: MemberKind
    changes: MemberOverride


class MarkProductionReady(_Model):
    """Mark the current state as production ready (ADR 042). Any later change clears it."""

    kind: Literal["mark_production_ready"] = "mark_production_ready"


class DeleteMember(_Model):
    kind: Literal["delete_member"] = "delete_member"
    member_id: str


class RestoreMember(_Model):
    """Undo all hand changes to one member (overrides and deletion)."""

    kind: Literal["restore_member"] = "restore_member"
    member_id: str


class Bound(StrEnum):
    """One side of a hand-placed member's bounding box (ADR 015)."""

    FROM_FRAME = "from_frame"  # aft, an x plane
    TO_FRAME = "to_frame"  # fore, an x plane
    Y_MIN = "y_min"
    Y_MAX = "y_max"
    Z_MIN = "z_min"
    Z_MAX = "z_max"


class AddMember(_Model):
    """Add a member by hand. Transverse members are placed on a frame (they follow the frame
    when the spacing changes); longitudinal members and girders on a y or z plane.

    A plate (``bulkhead``) can lie on any plane: on a frame it is a transverse bulkhead, on
    a y plane a longitudinal bulkhead, on a z plane a platform or flat. A stiffener is a
    ``frame`` on a frame or a ``longitudinal`` on a y or z plane. The bounds below cut the
    member to a box (ADR 015); frames are references, so bounded members follow the grid."""

    kind: Literal["add_member"] = "add_member"
    member_kind: MemberKind
    member_id: str | None = Field(default=None, description="Assigned by the server.")
    frame: int | None = None
    axis: PlaneAxis | None = None
    position_mm: float | None = None
    thickness_mm: float | None = Field(default=None, gt=0, le=200)
    web_height_mm: float | None = Field(default=None, gt=0, le=5000)
    profile: str | None = None
    from_frame: int | None = Field(default=None, description="Aft bound (y/z-plane members).")
    to_frame: int | None = Field(default=None, description="Fore bound (y/z-plane members).")
    y_min_mm: float | None = None
    y_max_mm: float | None = None
    z_min_mm: float | None = None
    z_max_mm: float | None = None
    bound_refs: dict[Bound, str] = Field(
        default_factory=dict,
        description="Bounds taken from another member's moulded plane (member id per bound). "
        "They follow that member when it moves, and win over the numeric bound.",
    )


VesselOperation = Annotated[
    SetFrameSpacing
    | SetLongitudinalSpacing
    | ResetGrid
    | SetGeneratorParams
    | OverrideMember
    | OverrideKind
    | OverrideMembers
    | DeleteMember
    | RestoreMember
    | AddMember
    | CopyMemberEdits
    | SaveTemplate
    | ApplyTemplate
    | MarkProductionReady,
    Field(discriminator="kind"),
]


class History(_Model):
    """Position in the operation log. Undo moves ``head`` back, redo forward; a new
    operation after an undo discards the undone ones (they stay in the log, marked)."""

    head: int
    total: int
    can_undo: bool
    can_redo: bool


class Vessel(_Model):
    id: str
    name: str
    shell: Shell | None = None
    grid: Grid | None = None
    params: GeneratorParams | None = None


class OperationAuthor(StrEnum):
    HUMAN = "human"
    AI = "ai"


class Operation(_Model):
    """One entry in the shared operation log (human and AI edits alike). The log is the
    model's feature history (ADR 018): the client lists it and can roll back to any entry."""

    id: str
    seq: int
    author: OperationAuthor
    kind: str = Field(description="Operation type, e.g. 'import_shell', 'set_frame_spacing'.")
    params: dict[str, Any] = Field(default_factory=dict)
    prompt: str | None = Field(default=None, description="User prompt, when author is ai.")
    created_at: datetime
    active: bool = Field(
        default=True, description="False when undone (or discarded by a later operation)."
    )
    discarded: bool = Field(
        default=False,
        description="Undone and then replaced by a later operation: no longer redoable.",
    )


class Rollback(_Model):
    """Move the rollback bar: entries up to and including ``seq`` apply, later ones are
    undone but stay redoable until a new operation replaces them. ``seq`` 0 = bare hull."""

    seq: int = Field(ge=0)


class AgentRequest(_Model):
    """A plain-language instruction for the design agent (ADR 013)."""

    prompt: str = Field(min_length=1, max_length=4000)
    selection: list[str] = Field(
        default_factory=list,
        max_length=1000,
        description="Member ids selected in the model; 'this' / 'these' in the prompt (ADR 035).",
    )


class AgentStep(_Model):
    """One tool call the agent made, for display."""

    tool: str
    summary: str
    error: bool = False


class AgentQuestion(_Model):
    """A question the agent asks back instead of guessing, with answers to click (ADR 036)."""

    question: str
    options: list[str] = Field(default_factory=list, max_length=4)


class AgentCheck(_Model):
    """A claim of the agent ("all 18 web frames 1400 mm") that Keel re-measured (ADR 036)."""

    claim: str
    ok: bool
    detail: str = Field(description="What Keel measured, in English.")


class AgentReply(_Model):
    """What the agent did for one prompt. Its edits are ordinary operations in the log
    (author ai, with the prompt), so they can be undone like any other edit."""

    shell_id: str
    prompt: str
    reply: str = Field(description="Plain-language explanation, in the user's language.")
    operations: list[Operation] = Field(default_factory=list)
    steps: list[AgentStep] = Field(default_factory=list)
    questions: list[AgentQuestion] = Field(default_factory=list)
    checks: list[AgentCheck] = Field(default_factory=list)
    stop_reason: str
    provider: str
    model: str
    compute_ms: float


class AgentStatus(_Model):
    """Whether a language model is configured, and where it runs."""

    available: bool
    provider: str | None = None
    model: str | None = None
    region: str | None = None
    reason: str | None = None


class Project(_Model):
    schema_version: str = SCHEMA_VERSION
    id: str
    name: str
    vessels: list[Vessel] = Field(default_factory=list)
    operations: list[Operation] = Field(default_factory=list)


GridView.model_rebuild()
