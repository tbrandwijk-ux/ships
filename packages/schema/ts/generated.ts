/* Generated from packages/schema (Pydantic). Do not edit; run pnpm --filter @keel/schema generate. */

export type HullFormat = 'step' | 'iges';
export type OperationAuthor = 'human' | 'ai';

export interface Keel {
  BoundingBox?: BoundingBox;
  HullFormat?: HullFormat;
  Operation?: Operation;
  OperationAuthor?: OperationAuthor;
  Project?: Project;
  Shell?: Shell;
  ShellIssue?: ShellIssue;
  ShellStats?: ShellStats;
  Vec3?: Vec3;
  Vessel?: Vessel;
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
