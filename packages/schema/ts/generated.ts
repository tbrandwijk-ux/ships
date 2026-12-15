/* Generated from packages/schema (Pydantic). Do not edit; run pnpm --filter @keel/schema generate. */

export type PlaneAxis = 'x' | 'y' | 'z';
export type MemberKind =
  | 'shell_plate'
  | 'deck_plate'
  | 'bulkhead'
  | 'frame'
  | 'web_frame'
  | 'longitudinal'
  | 'girder'
  | 'wall_plate'
  | 'deck_beam'
  | 'stiffener'
  | 'floor'
  | 'bracket'
  | 'tank_top'
  | 'pillar';
export type OperationAuthor = 'human' | 'ai';
export type BodyKind = 'hull' | 'deckhouse';
export type Material = 'steel' | 'aluminium';
/**
 * One side of a hand-placed member's bounding box (ADR 015).
 */
export type Bound = 'from_frame' | 'to_frame' | 'y_min' | 'y_max' | 'z_min' | 'z_max';
export type Joint = 'deck' | 'bottom';
/**
 * How an ordinary frame joins the deck beam (deck joint) or the floor (bottom joint),
 * ADR 022.
 */
export type ConnectionType = 'bracket' | 'continuous' | 'direct';
/**
 * Kinds of detail the detailing pass and hand cut-outs make (ADR 040, ADR 042).
 */
export type DetailKind =
  'slot' | 'collar' | 'scallop' | 'drain' | 'cutout' | 'lightening' | 'manhole' | 'slot_weld';
/**
 * How an ordinary frame joins the deck beam (deck joint) or the floor (bottom joint),
 * ADR 022.
 */
export type ConnectionType1 = 'bracket' | 'continuous' | 'direct';
/**
 * How an ordinary frame joins the deck beam (deck joint) or the floor (bottom joint),
 * ADR 022.
 */
export type ConnectionType2 = 'bracket' | 'continuous' | 'direct';
export type Material1 = 'steel' | 'aluminium';
/**
 * Which side of the model surface the shell and deck plating lies on (ADR 010).
 */
export type PlatingSide = 'inside' | 'outside';
/**
 * Set of defaults the generator follows (ADR 044).
 */
export type StructureStyle = 'classic' | 'aluminium_longitudinal';
export type StructuralSystem = 'transverse' | 'longitudinal';
export type GridLineKind = 'frame' | 'buttock' | 'waterline';
export type HullFormat = 'step' | 'iges';
export type ProfileType = 'HP' | 'L' | 'T' | 'FB';
export type MemberSource = 'generated' | 'manual';
export type MemberSource1 = 'generated' | 'manual';
/**
 * Which side of the model surface the shell and deck plating lies on (ADR 010).
 */
export type PlatingSide1 = 'inside' | 'outside';
export type ShellPartKind = 'hull' | 'deck';
export type ReferenceKind = 'baseline' | 'tank_top' | 'main_deck' | 'house_floor' | 'house_deck';

export interface Keel {
  AddMember?: AddMember;
  AgentCheck?: AgentCheck;
  AgentQuestion?: AgentQuestion;
  AgentReply?: AgentReply;
  AgentRequest?: AgentRequest;
  AgentStatus?: AgentStatus;
  AgentStep?: AgentStep;
  ApplyTemplate?: ApplyTemplate;
  BlockDivision?: BlockDivision;
  Body?: Body;
  BodyKind?: BodyKind;
  Bound?: Bound;
  BoundingBox?: BoundingBox;
  ConnectionRange?: ConnectionRange;
  ConnectionType?: ConnectionType;
  CopyMemberEdits?: CopyMemberEdits;
  Cutout?: Cutout;
  DeleteMember?: DeleteMember;
  DetailKind?: DetailKind;
  DetailMark?: DetailMark;
  Frame?: Frame;
  FrameTable?: FrameTable;
  GeneratorParams?: GeneratorParams;
  Grid?: Grid;
  GridLine?: GridLine;
  GridLineKind?: GridLineKind;
  GridView?: GridView;
  History?: History;
  HullFormat?: HullFormat;
  Joint?: Joint;
  LongitudinalTable?: LongitudinalTable;
  MarkProductionReady?: MarkProductionReady;
  Material?: Material;
  Member?: Member;
  MemberKind?: MemberKind;
  MemberOverride?: MemberOverride;
  MemberPlane?: MemberPlane;
  MemberSource?: MemberSource1;
  MemberTemplate?: MemberTemplate;
  Operation?: Operation;
  OperationAuthor?: OperationAuthor;
  OverrideKind?: OverrideKind;
  OverrideMember?: OverrideMember;
  OverrideMembers?: OverrideMembers;
  PlaneAxis?: PlaneAxis;
  PlatePiece?: PlatePiece;
  PlatingSide?: PlatingSide1;
  Production?: Production;
  Profile?: Profile;
  ProfileType?: ProfileType;
  Project?: Project;
  ReferenceKind?: ReferenceKind;
  ReferencePlane?: ReferencePlane;
  ResetGrid?: ResetGrid;
  RestoreMember?: RestoreMember;
  Rollback?: Rollback;
  SaveTemplate?: SaveTemplate;
  SetFrameSpacing?: SetFrameSpacing;
  SetGeneratorParams?: SetGeneratorParams;
  SetLongitudinalSpacing?: SetLongitudinalSpacing;
  Shell?: Shell;
  ShellIssue?: ShellIssue;
  ShellPart?: ShellPart;
  ShellPartKind?: ShellPartKind;
  ShellStats?: ShellStats;
  StructuralSystem?: StructuralSystem;
  Structure?: Structure;
  StructureProgress?: StructureProgress;
  StructureStyle?: StructureStyle;
  Vec3?: Vec3;
  Vessel?: Vessel;
  Zone?: Zone;
}
/**
 * Add a member by hand. Transverse members are placed on a frame (they follow the frame
 * when the spacing changes); longitudinal members and girders on a y or z plane.
 *
 * A plate (``bulkhead``) can lie on any plane: on a frame it is a transverse bulkhead, on
 * a y plane a longitudinal bulkhead, on a z plane a platform or flat. A stiffener is a
 * ``frame`` on a frame or a ``longitudinal`` on a y or z plane. The bounds below cut the
 * member to a box (ADR 015); frames are references, so bounded members follow the grid.
 */
export interface AddMember {
  axis: PlaneAxis | null;
  /**
   * Bounds taken from another member's moulded plane (member id per bound). They follow that member when it moves, and win over the numeric bound.
   */
  bound_refs: {
    [k: string]: string;
  };
  frame: number | null;
  /**
   * Aft bound (y/z-plane members).
   */
  from_frame: number | null;
  kind: 'add_member';
  /**
   * Assigned by the server.
   */
  member_id: string | null;
  member_kind: MemberKind;
  position_mm: number | null;
  profile: string | null;
  thickness_mm: number | null;
  /**
   * Fore bound (y/z-plane members).
   */
  to_frame: number | null;
  web_height_mm: number | null;
  y_max_mm: number | null;
  y_min_mm: number | null;
  z_max_mm: number | null;
  z_min_mm: number | null;
}
/**
 * A claim of the agent ("all 18 web frames 1400 mm") that Keel re-measured (ADR 036).
 */
export interface AgentCheck {
  claim: string;
  /**
   * What Keel measured, in English.
   */
  detail: string;
  ok: boolean;
}
/**
 * A question the agent asks back instead of guessing, with answers to click (ADR 036).
 */
export interface AgentQuestion {
  /**
   * @maxItems 4
   */
  options:
    [] | [string] | [string, string] | [string, string, string] | [string, string, string, string];
  question: string;
}
/**
 * What the agent did for one prompt. Its edits are ordinary operations in the log
 * (author ai, with the prompt), so they can be undone like any other edit.
 */
export interface AgentReply {
  checks: AgentCheck[];
  compute_ms: number;
  model: string;
  operations: Operation[];
  prompt: string;
  provider: string;
  questions: AgentQuestion[];
  /**
   * Plain-language explanation, in the user's language.
   */
  reply: string;
  shell_id: string;
  steps: AgentStep[];
  stop_reason: string;
}
/**
 * One entry in the shared operation log (human and AI edits alike). The log is the
 * model's feature history (ADR 018): the client lists it and can roll back to any entry.
 */
export interface Operation {
  /**
   * False when undone (or discarded by a later operation).
   */
  active: boolean;
  author: OperationAuthor;
  created_at: string;
  /**
   * Undone and then replaced by a later operation: no longer redoable.
   */
  discarded: boolean;
  id: string;
  /**
   * Operation type, e.g. 'import_shell', 'set_frame_spacing'.
   */
  kind: string;
  params: {
    [k: string]: unknown;
  };
  /**
   * User prompt, when author is ai.
   */
  prompt: string | null;
  seq: number;
}
/**
 * One tool call the agent made, for display.
 */
export interface AgentStep {
  error: boolean;
  summary: string;
  tool: string;
}
/**
 * A plain-language instruction for the design agent (ADR 013).
 */
export interface AgentRequest {
  prompt: string;
  /**
   * Member ids selected in the model; 'this' / 'these' in the prompt (ADR 035).
   *
   * @maxItems 1000
   */
  selection: string[];
}
/**
 * Whether a language model is configured, and where it runs.
 */
export interface AgentStatus {
  available: boolean;
  model: string | null;
  provider: string | null;
  reason: string | null;
  region: string | null;
}
export interface ApplyTemplate {
  kind: 'apply_template';
  name: string;
  /**
   * @minItems 1
   */
  targets: [string, ...string[]];
}
/**
 * A block: a length of the ship between two block butts (ADR 041).
 */
export interface BlockDivision {
  from_frame: number | null;
  id: string;
  name: string;
  to_frame: number | null;
  x0_mm: number;
  x1_mm: number;
}
/**
 * A solid of the skin model, recognised as hull or deckhouse (ADR 017).
 */
export interface Body {
  bbox: BoundingBox;
  /**
   * 'hull', or 'house1', 'house2' ... from low to high.
   */
  id: string;
  kind: BodyKind;
  /**
   * Name of the solid in the file.
   */
  label: string | null;
  material: Material;
  name: string;
}
/**
 * Axis-aligned bounding box in millimetres, ship axes.
 */
export interface BoundingBox {
  max: Vec3;
  min: Vec3;
}
export interface Vec3 {
  x: number;
  y: number;
  z: number;
}
/**
 * Another connection type for frames from_frame..to_frame (inclusive) at one joint.
 */
export interface ConnectionRange {
  from_frame: number;
  joint: Joint;
  to_frame: number;
  type: ConnectionType;
}
/**
 * Copy one member's hand changes (not its place) to other members (ADR 025).
 */
export interface CopyMemberEdits {
  kind: 'copy_member_edits';
  member_id: string;
  /**
   * @minItems 1
   */
  targets: [string, ...string[]];
}
/**
 * A cut-out sketched on a planar member's plane (ADR 042): a rectangle with rounded
 * corners, centred at (u, v) in the plane. On an x plane u = y and v = z, on a y plane
 * u = x and v = z, on a z plane u = x and v = y. A circle is a square with radius = half
 * its width.
 */
export interface Cutout {
  height_mm: number;
  radius_mm: number;
  u_mm: number;
  v_mm: number;
  width_mm: number;
}
export interface DeleteMember {
  kind: 'delete_member';
  member_id: string;
}
/**
 * Where a detail sits, so the client can show it as a symbol at screen size (ADR 042).
 */
export interface DetailMark {
  kind: DetailKind;
  x_mm: number;
  y_mm: number;
  z_mm: number;
}
export interface Frame {
  number: number;
  x: number;
  zone_id: string;
}
/**
 * Zones ordered aft to fore, contiguous: zone[i].to_frame == zone[i+1].from_frame.
 */
export interface FrameTable {
  zones: Zone[];
}
/**
 * A range of frames with one frame spacing, e.g. 'Middenschip', Fr 31 to Fr 123.
 *
 * Frame f sits at x = sum of the spacings from frame 0 to f; frame 0 is at x = 0 (the
 * model's zero point, usually the aft perpendicular). Zone boundaries are always on a frame.
 */
export interface Zone {
  frame_spacing_mm: number;
  from_frame: number;
  id: string;
  name: string;
  /**
   * Last frame of the zone (inclusive boundary).
   */
  to_frame: number;
}
/**
 * The ~10 parameters the deterministic generator needs. None = derive a default.
 *
 * ASSUMPTIONS for all defaults are listed in ADR 007.
 */
export interface GeneratorParams {
  /**
   * Longest block.
   */
  block_length_mm: number;
  bottom_connection: ConnectionType1;
  bottom_longitudinal_profile: string | null;
  /**
   * Bottom and bilge plating, up to bottom_to_z_mm.
   */
  bottom_thickness_mm: number | null;
  /**
   * Height up to which the shell gets the bottom thickness.
   */
  bottom_to_z_mm: number | null;
  /**
   * Bracket arm length as a multiple of the frame profile height. Rule minimum is 2x (ICS large yachts 612.3); 2.5x is our ASSUMPTION.
   */
  bracket_arm_factor: number;
  bulkhead_frames: number[] | null;
  bulkhead_thickness_mm: number | null;
  centre_girder_thickness_mm: number | null;
  /**
   * Overlap of a collar plate onto the bulkhead around the slot. None = 3x the collar thickness, at most 50 mm (IACS CSR Pt 1 Ch 12 Sec 3 4.1.3, ADR 043).
   */
  collar_lap_mm: number | null;
  /**
   * Collar plate thickness. None = the bulkhead's own thickness (ASSUMPTION, common yard practice, ADR 043).
   */
  collar_thickness_mm: number | null;
  /**
   * Watertight bulkheads get a slot with a collar plate where a longitudinal passes through (ADR 042). Off = the longitudinal is cut at the bulkhead.
   */
  collars: boolean;
  connection_ranges: ConnectionRange[];
  deck_connection: ConnectionType2;
  deck_girder_profile: string | null;
  /**
   * Longitudinal deck girders; empty list = none.
   */
  deck_girder_y_mm: number[] | null;
  deck_longitudinal_profile: string | null;
  /**
   * Widest deck plate. None = the style's default.
   */
  deck_plate_width_mm: number | null;
  deck_thickness_mm: number | null;
  /**
   * Semicircular drain holes in floors at the shell; 0 = none.
   */
  drain_hole_radius_mm: number;
  /**
   * Height of the plate floors. None = girder height.
   */
  floor_height_mm: number | null;
  floor_hole_radius_mm: number | null;
  /**
   * Lightening holes between girders in the floors of web frames (ADR 044).
   */
  floor_holes: boolean | null;
  floor_thickness_mm: number | null;
  /**
   * Catalogue designation.
   */
  frame_profile: string | null;
  girder_height_mm: number | null;
  /**
   * Side girders.
   */
  girder_thickness_mm: number | null;
  /**
   * Bottom girders incl. centre girder (y = 0).
   */
  girder_y_mm: number[] | null;
  hole_flange_thickness_mm: number | null;
  /**
   * Flange around floor lightening holes; 0 = none.
   */
  hole_flange_width_mm: number | null;
  keel_bracket_thickness_mm: number | null;
  /**
   * Brackets on both sides of the centre girder between webs.
   */
  keel_brackets: boolean | null;
  /**
   * Side longitudinals; also bottom and deck unless set.
   */
  longitudinal_profile: string | null;
  material: Material1;
  pillar_diameter_mm: number | null;
  /**
   * A pillar under each deck girder every n web frames.
   */
  pillar_every: number | null;
  pillar_wall_mm: number | null;
  /**
   * Longest plate.
   */
  plate_length_mm: number;
  /**
   * Widest plate (strake).
   */
  plate_width_mm: number;
  plating_side: PlatingSide;
  /**
   * Weld scallops in floors where a girder meets the shell.
   */
  scallop_radius_mm: number;
  /**
   * Side shell; also the bottom unless that is set.
   */
  shell_thickness_mm: number | null;
  /**
   * Slot clearance per side of a passing longitudinal.
   */
  slot_clearance_mm: number | null;
  /**
   * Slots in frames, web frames and floors where longitudinals pass through.
   */
  slots: boolean;
  /**
   * Split plates wider than the plate width into equal strips (ADR 042).
   */
  split_oversize: boolean;
  /**
   * Set of defaults (ADR 044). None = aluminium with longitudinal framing in every zone gives 'aluminium_longitudinal', anything else 'classic'.
   */
  style: StructureStyle | null;
  /**
   * Material of the deckhouses. None = same as the hull.
   */
  superstructure_material: Material | null;
  /**
   * Structural system per zone id; missing = default.
   */
  systems: {
    [k: string]: StructuralSystem;
  };
  /**
   * Manholes and slot welds in the tank top (ADR 044).
   */
  tank_top_details: boolean | null;
  /**
   * Flat bars under the tank top. Empty string = none.
   */
  tank_top_longitudinal_profile: string | null;
  tank_top_thickness_mm: number | null;
  /**
   * Height of the tank top (inner bottom). None = the style's default; the classic style has no tank top plate.
   */
  tank_top_z_mm: number | null;
  /**
   * Keerspant: transverse members take their thickness towards this frame, members on it are centred. None = the frame at the widest section of the hull.
   */
  turning_frame: number | null;
  /**
   * A watertight floor every n web frames (tank boundaries); 0 = none.
   */
  watertight_floor_every: number | null;
  watertight_floor_thickness_mm: number | null;
  /**
   * Radius of the inner corners of web frame rings.
   */
  web_corner_radius_mm: number | null;
  web_flange_thickness_mm: number | null;
  /**
   * Face plate on the free edge of web frames; 0 = none.
   */
  web_flange_width_mm: number | null;
  web_frame_every: number;
  web_frame_height_mm: number | null;
  /**
   * Web frames (rings). None = bulkhead thickness.
   */
  web_frame_thickness_mm: number | null;
}
export interface Grid {
  frames: FrameTable;
  longitudinals: LongitudinalTable;
}
/**
 * Longitudinal reference planes, as constant spacings from the centreline and baseline.
 *
 * ASSUMPTION (iteration 1): longitudinals are planes y = k*s (incl. the centreline) and
 * z = k*s. Girth-based spacing along the shell follows with the generator (iteration 2).
 */
export interface LongitudinalTable {
  /**
   * Vertical planes.
   */
  y_spacing_mm: number | null;
  /**
   * Horizontal planes.
   */
  z_spacing_mm: number | null;
}
/**
 * Intersection of one grid plane with the shell, as polylines in mm (ship axes).
 */
export interface GridLine {
  kind: GridLineKind;
  /**
   * e.g. 'Fr 42', 'y 1800', 'z 2400'.
   */
  label: string;
  /**
   * Each polyline is a flat list x0, y0, z0, x1, y1, z1, ... in mm.
   */
  polylines: number[][];
  position_mm: number;
  zone_boundary: boolean;
}
/**
 * A grid plus everything derived from it for display.
 */
export interface GridView {
  compute_ms: number;
  frames: Frame[];
  grid: Grid;
  history: History | null;
  lines: GridLine[];
  shell_id: string;
}
/**
 * Position in the operation log. Undo moves ``head`` back, redo forward; a new
 * operation after an undo discards the undone ones (they stay in the log, marked).
 */
export interface History {
  can_redo: boolean;
  can_undo: boolean;
  head: number;
  total: number;
}
/**
 * Mark the current state as production ready (ADR 042). Any later change clears it.
 */
export interface MarkProductionReady {
  kind: 'mark_production_ready';
}
/**
 * One structural member. Geometry is derived from (shell, grid, parameters).
 *
 * Plates carry a thickness, profiles a section. Web frames and girders are plates with a
 * web height (their depth measured from the shell).
 */
export interface Member {
  /**
   * Molded area of the member face.
   */
  area_m2: number | null;
  /**
   * Bracket arm length (brackets).
   */
  arm_mm: number | null;
  /**
   * Id of the body (solid) the member belongs to, e.g. 'hull'.
   */
  body: string | null;
  /**
   * Frames: how the frame joins the floor (ADR 022).
   */
  bottom_connection: ConnectionType | null;
  /**
   * Web frames: radius of the inner corners.
   */
  corner_radius_mm: number | null;
  /**
   * Hand cut-outs (ADR 042).
   */
  cutouts: Cutout[];
  /**
   * Frames: how the frame joins the deck beam (ADR 022).
   */
  deck_connection: ConnectionType | null;
  frame: number | null;
  /**
   * Lightening holes.
   */
  hole_diameter_mm: number | null;
  hole_spacing_mm: number | null;
  /**
   * Stable id, e.g. 'frame:42', 'long:y:1300', 'bhd:12'.
   */
  id: string;
  kind: MemberKind;
  /**
   * Details in this member, for symbols (ADR 042).
   */
  marks: DetailMark[];
  material: Material;
  /**
   * Name of this member's mesh; it changes when its geometry changes. The client fetches only meshes it does not have yet.
   */
  mesh_key: string | null;
  name: string;
  /**
   * Fields set by hand that override the generator.
   */
  overridden: string[];
  plane: MemberPlane | null;
  profile: Profile | null;
  /**
   * Stiffeners: end snipe.
   */
  snipe_angle_deg: number | null;
  snipe_toe_mm: number | null;
  source: MemberSource;
  thickness_mm: number | null;
  /**
   * Volume of the member solid.
   */
  volume_m3: number | null;
  web_height_mm: number | null;
  zone_id: string | null;
}
/**
 * Molded plane of a planar member: coordinate[axis] == position_mm.
 */
export interface MemberPlane {
  axis: PlaneAxis;
  position_mm: number;
}
/**
 * A stiffener cross-section. Dimensions in mm.
 */
export interface Profile {
  /**
   * e.g. 'HP 160x8', 'L 150x90x10', 'FB 100x8'.
   */
  designation: string;
  flange_thickness_mm: number | null;
  flange_width_mm: number | null;
  height_mm: number;
  type: ProfileType;
  web_thickness_mm: number;
}
/**
 * Hand changes to one member. They are kept by member id, so they survive a regeneration
 * (e.g. a new frame spacing). ``frame`` moves a transverse member to another frame and
 * ``offset_mm`` places it off the frame (it still follows the frame); ``position_mm``
 * moves a longitudinal member's plane.
 */
export interface MemberOverride {
  /**
   * Brackets: arm length of this bracket.
   */
  arm_mm: number | null;
  /**
   * Frames: connection to the floor, wins over ranges.
   */
  bottom_connection: ConnectionType | null;
  /**
   * Web frames: inner corner radius; 0 = sharp.
   */
  corner_radius_mm: number | null;
  /**
   * Hand cut-outs; replaces the member's list.
   */
  cutouts: Cutout[] | null;
  /**
   * Frames: connection to the deck beam, wins over ranges.
   */
  deck_connection: ConnectionType | null;
  frame: number | null;
  /**
   * Floors and web frames: lightening holes of this diameter; 0 = none.
   */
  hole_diameter_mm: number | null;
  /**
   * Centre distance; None = 2.5 x diameter.
   */
  hole_spacing_mm: number | null;
  material: Material | null;
  /**
   * Transverse: distance from its frame.
   */
  offset_mm: number | null;
  position_mm: number | null;
  /**
   * Catalogue designation.
   */
  profile: string | null;
  /**
   * Stiffeners: snipe both free ends at this angle to the shell; 0 = square.
   */
  snipe_angle_deg: number | null;
  /**
   * Height of the snipe toe; None = 15 mm.
   */
  snipe_toe_mm: number | null;
  thickness_mm: number | null;
  web_height_mm: number | null;
}
/**
 * Named set of member changes, e.g. a frame detail to reuse.
 */
export interface MemberTemplate {
  changes: MemberOverride;
  member_kind: MemberKind;
  name: string;
}
/**
 * Hand changes to every member of one kind at once, e.g. all web frames 1200 mm high
 * (ADR 030). Kept per kind (and body), so members generated later get them too. A later
 * change to one member wins over it; it wins over earlier changes to single members.
 * Place fields (frame, offset_mm, position_mm) are not allowed.
 */
export interface OverrideKind {
  /**
   * 'hull', 'house1'...; None = all.
   */
  body: string | null;
  changes: MemberOverride;
  kind: 'override_kind';
  member_kind: MemberKind;
}
export interface OverrideMember {
  changes: MemberOverride;
  kind: 'override_member';
  member_id: string;
}
/**
 * The same hand changes to several selected members in one step (ADR 031).
 */
export interface OverrideMembers {
  changes: MemberOverride;
  kind: 'override_members';
  /**
   * @minItems 1
   */
  member_ids: [string, ...string[]];
}
/**
 * One plate of the shell or deck after plate splitting (ADR 041).
 */
export interface PlatePiece {
  area_m2: number;
  block: string;
  /**
   * e.g. 'K-3' (strake K, plate 3 from aft).
   */
  id: string;
  length_mm: number;
  part: 'shell' | 'deck';
  strake: string;
  /**
   * Mean width: area / length.
   */
  width_mm: number;
  x0_mm: number;
  x1_mm: number;
}
/**
 * Plate splitting and block division of the current structure, in 3D (ADR 041).
 */
export interface Production {
  /**
   * Block butts drawn on the hull, as seams.
   */
  block_lines: number[][];
  blocks: BlockDivision[];
  /**
   * Plate butts (transverse joints).
   */
  butts_x_mm: number[];
  compute_ms: number;
  /**
   * Plates larger than the plate size, by id.
   */
  oversize: string[];
  plates: PlatePiece[];
  /**
   * Seam and butt lines as flat polylines x0,y0,z0,x1,y1,z1,... (mm).
   */
  seams: number[][];
  shell_id: string;
  state_key: string;
}
export interface Project {
  id: string;
  name: string;
  operations: Operation[];
  schema_version: string;
  vessels: Vessel[];
}
export interface Vessel {
  grid: Grid | null;
  id: string;
  name: string;
  params: GeneratorParams | null;
  shell: Shell | null;
}
/**
 * The imported hull/deck/superstructure surfaces. Read-only after import.
 */
export interface Shell {
  bbox: BoundingBox;
  filename: string;
  format: HullFormat;
  id: string;
  import_ms: number;
  imported_at: string;
  issues: ShellIssue[];
  /**
   * URL of the binary glTF tessellation (metres, Y-up).
   */
  mesh_url: string;
  parts: ShellPart[];
  stats: ShellStats;
  tessellation_ms: number;
}
export interface ShellIssue {
  /**
   * Stable machine-readable code, e.g. 'open_shell'.
   */
  code: string;
  message: string;
  severity: 'info' | 'warning' | 'error';
}
/**
 * Faces of the shell grouped by role. ASSUMPTION: role is guessed from geometry
 * (near-horizontal, upward-facing faces in the upper half are deck), see ADR 006.
 */
export interface ShellPart {
  area_m2: number;
  face_count: number;
  kind: ShellPartKind;
}
export interface ShellStats {
  /**
   * True if every shell in the import is closed (watertight).
   */
  closed: boolean;
  face_count: number;
  shell_count: number;
  solid_count: number;
  surface_area_m2: number;
  /**
   * Enclosed volume, only when the shell is closed.
   */
  volume_m3: number | null;
}
/**
 * A horizontal reference plane recognised from the skin model (ADR 017).
 */
export interface ReferencePlane {
  body: string | null;
  id: string;
  kind: ReferenceKind;
  name: string;
  z_mm: number;
}
/**
 * Replace the grid by the default derived from the shell size.
 */
export interface ResetGrid {
  kind: 'reset_grid';
}
/**
 * Undo all hand changes to one member (overrides and deletion).
 */
export interface RestoreMember {
  kind: 'restore_member';
  member_id: string;
}
/**
 * Move the rollback bar: entries up to and including ``seq`` apply, later ones are
 * undone but stay redoable until a new operation replaces them. ``seq`` 0 = bare hull.
 */
export interface Rollback {
  seq: number;
}
/**
 * Save one member's hand changes (not its place) as a named template (ADR 025).
 */
export interface SaveTemplate {
  kind: 'save_template';
  member_id: string;
  member_kind: MemberKind;
  name: string;
}
/**
 * Change the frame spacing of one zone. The zone keeps its length as closely as a
 * whole number of frames allows; frames further from frame 0 are renumbered.
 */
export interface SetFrameSpacing {
  kind: 'set_frame_spacing';
  spacing_mm: number;
  zone_id: string;
}
/**
 * Replace the generator parameters (None fields fall back to defaults).
 */
export interface SetGeneratorParams {
  kind: 'set_generator_params';
  params: GeneratorParams;
}
export interface SetLongitudinalSpacing {
  kind: 'set_longitudinal_spacing';
  y_spacing_mm: number | null;
  z_spacing_mm: number | null;
}
/**
 * Generated structure for one shell, with the parameters it came from.
 */
export interface Structure {
  bodies: Body[];
  compute_ms: number;
  /**
   * Generated member ids removed by hand (restorable).
   */
  deleted: string[];
  issues: ShellIssue[];
  members: Member[];
  /**
   * Binary glTF, one node per member (node name = id).
   */
  mesh_url: string;
  /**
   * Longitudinals passing a watertight bulkhead without a collar (ADR 042).
   */
  open_penetrations: number;
  params: GeneratorParams;
  /**
   * The last change in the log marks this state as production ready.
   */
  production_ready: boolean;
  references: ReferencePlane[];
  resolved: GeneratorParams;
  shell_id: string;
  /**
   * Operation-log state this structure was generated for.
   */
  state_key: string;
  templates: MemberTemplate[];
}
/**
 * Answer while the structure is still being generated (HTTP 202, ADR 028): poll again.
 */
export interface StructureProgress {
  /**
   * Members built so far.
   */
  done: number;
  status: 'generating';
  /**
   * Members to build; 0 while planning.
   */
  total: number;
}
