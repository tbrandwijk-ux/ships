/* Generated from packages/schema (Pydantic). Do not edit; run pnpm --filter @keel/schema generate. */

export type GridLineKind = 'frame' | 'buttock' | 'waterline';
export type HullFormat = 'step' | 'iges';
export type OperationAuthor = 'human' | 'ai';
export type ShellPartKind = 'hull' | 'deck';

export interface Keel {
  BoundingBox?: BoundingBox;
  Frame?: Frame;
  FrameTable?: FrameTable;
  Grid?: Grid;
  GridLine?: GridLine;
  GridLineKind?: GridLineKind;
  GridView?: GridView;
  HullFormat?: HullFormat;
  LongitudinalTable?: LongitudinalTable;
  Operation?: Operation;
  OperationAuthor?: OperationAuthor;
  Project?: Project;
  ResetGrid?: ResetGrid;
  SetFrameSpacing?: SetFrameSpacing;
  SetLongitudinalSpacing?: SetLongitudinalSpacing;
  Shell?: Shell;
  ShellIssue?: ShellIssue;
  ShellPart?: ShellPart;
  ShellPartKind?: ShellPartKind;
  ShellStats?: ShellStats;
  Vec3?: Vec3;
  Vessel?: Vessel;
  Zone?: Zone;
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
  lines: GridLine[];
  shell_id: string;
}
/**
 * One entry in the shared operation log (human and AI edits alike).
 *
 * Not used yet in iteration 0; defined now so the log format is fixed early.
 */
export interface Operation {
  author: OperationAuthor;
  created_at: string;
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
 * Replace the grid by the default derived from the shell size.
 */
export interface ResetGrid {
  kind: 'reset_grid';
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
export interface SetLongitudinalSpacing {
  kind: 'set_longitudinal_spacing';
  y_spacing_mm: number | null;
  z_spacing_mm: number | null;
}
