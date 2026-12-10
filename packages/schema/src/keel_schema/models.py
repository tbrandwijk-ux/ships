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


class PlaneAxis(StrEnum):
    X = "x"
    Y = "y"
    Z = "z"


class MemberPlane(_Model):
    """Molded plane of a planar member: coordinate[axis] == position_mm."""

    axis: PlaneAxis
    position_mm: float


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
    mesh_key: str | None = Field(
        default=None,
        description="Name of this member's mesh; it changes when its geometry changes. "
        "The client fetches only meshes it does not have yet.",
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
    longitudinal_profile: str | None = None
    shell_thickness_mm: float | None = Field(default=None, gt=0)
    deck_thickness_mm: float | None = Field(default=None, gt=0)
    bulkhead_thickness_mm: float | None = Field(default=None, gt=0)
    plating_side: PlatingSide = PlatingSide.INSIDE
    turning_frame: int | None = Field(
        default=None,
        description="Keerspant: transverse members take their thickness towards this frame, "
        "members on it are centred. None = the frame at the widest section of the hull.",
    )
    superstructure_material: Material | None = Field(
        default=None, description="Material of the deckhouses. None = same as the hull."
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


class CheckStatus(StrEnum):
    OK = "ok"  # utilisation <= 0.9
    TIGHT = "tight"  # 0.9 < utilisation <= 1.0
    FAIL = "fail"  # utilisation > 1.0
    NOT_CHECKED = "not_checked"  # no rule applies or input is missing


class RuleQuantity(StrEnum):
    THICKNESS = "thickness_mm"
    SECTION_MODULUS = "section_modulus_cm3"
    SHEAR_AREA = "shear_area_cm2"


class RuleCheck(_Model):
    """One requirement on one member: required vs present, with the working shown."""

    member_id: str
    rule: str = Field(description="Article reference, e.g. 'ISO 12215-5:2019 10.3'.")
    location: str = Field(description="Where on the member, e.g. 'bodem, zone mid'.")
    quantity: RuleQuantity
    required: float
    present: float
    utilisation: float = Field(description="required / present; > 1 fails.")
    status: CheckStatus
    pressure_kn_m2: float | None = None
    explanation: str = Field(description="Formula with the numbers filled in.")


class RuleBasis(_Model):
    """Craft data the rule check used (derived from the shell unless set in RuleParams)."""

    design_category: DesignCategory
    k_dc: float
    lwl_m: float
    bwl_m: float
    draft_mm: float
    waterline_z_mm: float
    displacement_t: float
    speed_kn: float
    material: Material
    yield_mpa: float = Field(description="Yield strength in the welded condition.")
    uts_mpa: float = Field(description="Tensile strength in the welded condition.")
    plate_design_stress_mpa: float
    stiffener_design_stress_mpa: float
    stiffener_shear_stress_mpa: float


class RuleReport(_Model):
    """Result of checking a structure against a rule set."""

    shell_id: str
    standard: str
    state_key: str
    params: RuleParams
    basis: RuleBasis
    checks: list[RuleCheck]
    issues: list[ShellIssue] = Field(default_factory=list)
    compute_ms: float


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


class OverrideMember(_Model):
    kind: Literal["override_member"] = "override_member"
    member_id: str
    changes: MemberOverride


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


class DesignCategory(StrEnum):
    """ISO 12215-5 design category (sea state the craft is designed for)."""

    A = "A"  # ocean
    B = "B"  # offshore
    C = "C"  # inshore
    D = "D"  # sheltered waters


class RuleParams(_Model):
    """Inputs for the rule check that the shell does not carry. None = derive a default
    (ASSUMPTIONS in ADR 012)."""

    design_category: DesignCategory = DesignCategory.A
    draft_mm: float | None = Field(
        default=None, gt=0, description="Draft above the lowest point of the hull."
    )
    displacement_t: float | None = Field(
        default=None, gt=0, description="Loaded displacement mLDC in tonnes."
    )
    speed_kn: float | None = Field(default=None, gt=0, description="Maximum speed in knots.")


class SetRuleParams(_Model):
    """Replace the rule-check inputs (None fields fall back to defaults)."""

    kind: Literal["set_rule_params"] = "set_rule_params"
    params: RuleParams


VesselOperation = Annotated[
    SetFrameSpacing
    | SetLongitudinalSpacing
    | ResetGrid
    | SetGeneratorParams
    | OverrideMember
    | DeleteMember
    | RestoreMember
    | AddMember
    | SetRuleParams,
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
    """One entry in the shared operation log (human and AI edits alike).

    Not used yet in iteration 0; defined now so the log format is fixed early.
    """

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


class AgentRequest(_Model):
    """A plain-language instruction for the design agent (ADR 013)."""

    prompt: str = Field(min_length=1, max_length=4000)


class AgentStep(_Model):
    """One tool call the agent made, for display."""

    tool: str
    summary: str
    error: bool = False


class AgentReply(_Model):
    """What the agent did for one prompt. Its edits are ordinary operations in the log
    (author ai, with the prompt), so they can be undone like any other edit."""

    shell_id: str
    prompt: str
    reply: str = Field(description="Plain-language explanation, in the user's language.")
    operations: list[Operation] = Field(default_factory=list)
    steps: list[AgentStep] = Field(default_factory=list)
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
