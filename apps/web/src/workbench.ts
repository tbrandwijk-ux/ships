import type {
  AddMember,
  Cutout,
  DetailKind,
  Frame,
  Member,
  Operation,
  Production,
  Structure,
} from '@keel/schema';
import { modelStatus } from './status';

/**
 * The redesigned shell (ADR 042): the route from skin to production as five workbenches,
 * each with its own tools, an inspector on the right and a frame ruler at the bottom.
 */
export type Phase = 'shell' | 'setup' | 'structure' | 'detail' | 'production';
export type PhaseState = 'ok' | 'warn' | 'todo';

export const PHASES: { id: Phase; label: string }[] = [
  { id: 'shell', label: 'Shell' },
  { id: 'setup', label: 'Setup' },
  { id: 'structure', label: 'Structure' },
  { id: 'detail', label: 'Detail' },
  { id: 'production', label: 'Production' },
];

/** Status dot per workbench: green when its part of the route is done, amber when it needs
 * attention, grey when not started. */
export function phaseStates(args: {
  hasShell: boolean;
  shellErrors: number;
  setupDone: boolean;
  structure: Structure | null;
  oversize: number | null;
}): Record<Phase, PhaseState> {
  const s = args.structure;
  return {
    shell: !args.hasShell ? 'todo' : args.shellErrors > 0 ? 'warn' : 'ok',
    setup: args.setupDone ? 'ok' : 'todo',
    structure: !s ? 'todo' : modelStatus(s.members, []).problems.length > 0 ? 'warn' : 'ok',
    detail: !s ? 'todo' : s.open_penetrations > 0 ? 'warn' : 'ok',
    production: s?.production_ready ? 'ok' : args.oversize ? 'warn' : 'todo',
  };
}

/** Whether the set-up questions were answered for a hull, kept per browser. */
const SETUP_KEY = (shellId: string) => `keel.setup.${shellId}`;
export function loadSetupDone(shellId: string): boolean {
  try {
    return localStorage.getItem(SETUP_KEY(shellId)) === '1';
  } catch {
    return false;
  }
}
export function saveSetupDone(shellId: string) {
  try {
    localStorage.setItem(SETUP_KEY(shellId), '1');
  } catch {
    // private mode: the setup tab just stays grey
  }
}

export type ToolId =
  | 'select'
  | 'bulkhead'
  | 'long_bulkhead'
  | 'platform'
  | 'frame'
  | 'longitudinal'
  | 'sketch'
  | 'move'
  | 'copy'
  | 'mirror'
  | 'delete'
  | 'section'
  | 'grid';

export interface ToolDef {
  id: ToolId;
  label: string;
  key: string;
  /** Needs a selected member. */
  needsSelection?: boolean;
}

const SELECT: ToolDef = { id: 'select', label: 'Select', key: 'V' };
const SECTION: ToolDef = { id: 'section', label: 'Section at frame', key: 'S' };

/** The tool rail per workbench, in groups (an empty group draws a separator). */
export const TOOLS: Record<Phase, ToolDef[][]> = {
  shell: [[SELECT, SECTION]],
  setup: [[SELECT, { id: 'grid', label: 'Show frame grid', key: 'R' }, SECTION]],
  structure: [
    [SELECT],
    [
      { id: 'bulkhead', label: 'Transverse bulkhead', key: 'B' },
      { id: 'long_bulkhead', label: 'Longitudinal bulkhead', key: 'L' },
      { id: 'platform', label: 'Deck / platform', key: 'P' },
      { id: 'frame', label: 'Frame', key: 'F' },
      { id: 'longitudinal', label: 'Longitudinal', key: 'N' },
    ],
    [
      { id: 'sketch', label: 'Sketch on plane', key: 'K' },
      { id: 'move', label: 'Move', key: 'G', needsSelection: true },
      { id: 'copy', label: 'Copy edits to frame range', key: 'C', needsSelection: true },
      { id: 'mirror', label: 'Mirror to other side', key: 'M', needsSelection: true },
      { id: 'delete', label: 'Delete', key: '⌫', needsSelection: true },
    ],
    [SECTION],
  ],
  detail: [[SELECT], [{ id: 'sketch', label: 'Sketch cut-out', key: 'K' }], [SECTION]],
  production: [[SELECT, SECTION]],
};

/** The tool a key press selects in a workbench (case-insensitive), or null. */
export function toolForKey(phase: Phase, key: string): ToolId | null {
  const k =
    key.length === 1 ? key.toUpperCase() : key === 'Backspace' || key === 'Delete' ? '⌫' : '';
  for (const group of TOOLS[phase]) for (const t of group) if (t.key === k) return t.id;
  return null;
}

/** What each place tool adds: [plate or stiffener, plane axis]. */
export const PLACE_TOOL: Partial<Record<ToolId, ['plate' | 'stiffener', 'x' | 'y' | 'z']>> = {
  bulkhead: ['plate', 'x'],
  long_bulkhead: ['plate', 'y'],
  platform: ['plate', 'z'],
  frame: ['stiffener', 'x'],
  longitudinal: ['stiffener', 'y'],
};

export const DETAIL_KINDS: { kind: DetailKind; label: string; color: string; rule: string }[] = [
  {
    kind: 'slot',
    label: 'Slots',
    color: '#5b9bff',
    rule: 'Where a longitudinal passes a frame, web frame or floor.',
  },
  {
    kind: 'collar',
    label: 'Collars',
    color: '#b67cff',
    rule: 'Closes the slot in a watertight bulkhead.',
  },
  {
    kind: 'scallop',
    label: 'Weld scallops',
    color: '#f5a524',
    rule: 'At every crossing with a shell or deck seam weld.',
  },
  {
    kind: 'drain',
    label: 'Drain holes',
    color: '#3dd68c',
    rule: 'Lowest point of floors and frames at the shell.',
  },
  {
    kind: 'lightening',
    label: 'Lightening holes',
    color: '#e05fd0',
    rule: 'One per bay between girders in web-ring floors, with a face flange (aluminium style).',
  },
  {
    kind: 'manhole',
    label: 'Manholes',
    color: '#ffd84d',
    rule: 'Tank top, every second web bay between the girders (aluminium style).',
  },
  {
    kind: 'slot_weld',
    label: 'Slot welds',
    color: '#9aa4b2',
    rule: 'Tank top over each web ring, between the stiffeners below (aluminium style).',
  },
  {
    kind: 'cutout',
    label: 'Cut-outs',
    color: '#ff6b5f',
    rule: 'Sketched by hand on a member.',
  },
];

/** Detail count per kind over the given members. */
export function detailCounts(members: Member[]): Record<DetailKind, number> {
  const out: Record<DetailKind, number> = {
    slot: 0,
    collar: 0,
    scallop: 0,
    drain: 0,
    lightening: 0,
    manhole: 0,
    slot_weld: 0,
    cutout: 0,
  };
  for (const m of members) for (const d of m.marks ?? []) out[d.kind] += 1;
  return out;
}

export interface ReadyCheck {
  id: 'solids' | 'penetrations' | 'oversize' | 'issues' | 'blocks';
  ok: boolean;
  label: string;
  detail: string;
  /** A one-click fix the inspector can offer. */
  fix?: 'collars' | 'split';
}

/** The production readiness checklist (ADR 042): "Production ready" is only offered once
 * every check is green. */
export function readiness(structure: Structure, production: Production | null): ReadyCheck[] {
  const status = modelStatus(structure.members, structure.issues);
  const noSolid = structure.members.filter((m) => m.volume_m3 == null || m.volume_m3 <= 0).length;
  const errors = structure.issues.filter((i) => i.severity === 'error').length;
  const oversize = production?.oversize.length ?? 0;
  const pen = structure.open_penetrations;
  return [
    {
      id: 'solids',
      ok: noSolid === 0,
      label: 'Every member is a solid',
      detail:
        noSolid === 0
          ? `${status.members} members with thickness`
          : `${noSolid} without a solid: check them in Structure`,
    },
    {
      id: 'penetrations',
      ok: pen === 0,
      label: 'Watertight bulkheads closed',
      detail: pen === 0 ? 'No open slots in watertight members' : `${pen} open slots need a collar`,
      fix: pen === 0 ? undefined : 'collars',
    },
    {
      id: 'oversize',
      ok: production != null && oversize === 0,
      label: 'Plates within stock size',
      detail:
        production == null
          ? 'Plate division not loaded yet'
          : oversize === 0
            ? `${production.plates.length} plates fit the stock size`
            : `${oversize} plates wider than stock`,
      fix: production != null && oversize > 0 ? 'split' : undefined,
    },
    {
      id: 'issues',
      ok: errors === 0,
      label: 'No model errors',
      detail: errors === 0 ? 'Shell and structure checks pass' : `${errors} errors in the model`,
    },
    {
      id: 'blocks',
      ok: (production?.blocks.length ?? 0) > 0,
      label: 'Block division set',
      detail: production ? `${production.blocks.length} blocks` : 'Plate division not loaded yet',
    },
  ];
}

export type SketchShape = 'rect' | 'circle';

/** The plane coordinates (u, v) of a point in ship axes (mm), as cut-outs use them. */
export function toPlane(axis: 'x' | 'y' | 'z', p: { x: number; y: number; z: number }) {
  return axis === 'x' ? { u: p.y, v: p.z } : axis === 'y' ? { u: p.x, v: p.z } : { u: p.x, v: p.y };
}

/** A point in ship axes (mm) from plane coordinates. */
export function fromPlane(axis: 'x' | 'y' | 'z', position: number, u: number, v: number) {
  return axis === 'x'
    ? { x: position, y: u, z: v }
    : axis === 'y'
      ? { x: u, y: position, z: v }
      : { x: u, y: v, z: position };
}

/** A sketched shape between two drag corners (plane coordinates, mm) as a cut-out. Circles
 * take the larger side as diameter, centred on the first corner. Sizes snap to 10 mm. */
export function sketchCutout(
  a: { u: number; v: number },
  b: { u: number; v: number },
  shape: SketchShape,
  radius = 0,
): Cutout | null {
  const snap = (n: number) => Math.round(n / 10) * 10;
  if (shape === 'circle') {
    const d = snap(2 * Math.max(Math.abs(b.u - a.u), Math.abs(b.v - a.v)));
    if (d < 10) return null;
    return { u_mm: snap(a.u), v_mm: snap(a.v), width_mm: d, height_mm: d, radius_mm: d / 2 };
  }
  const w = snap(Math.abs(b.u - a.u));
  const h = snap(Math.abs(b.v - a.v));
  if (w < 10 || h < 10) return null;
  return {
    u_mm: snap((a.u + b.u) / 2),
    v_mm: snap((a.v + b.v) / 2),
    width_mm: w,
    height_mm: h,
    radius_mm: Math.min(radius, w / 2, h / 2),
  };
}

/** A plate on a transverse (x) plane filling a sketched rectangle. */
export function sketchPlate(frame: number, c: Cutout, thickness: number | null): AddMember {
  return {
    kind: 'add_member',
    member_kind: 'bulkhead',
    member_id: null,
    frame,
    axis: null,
    position_mm: null,
    thickness_mm: thickness,
    web_height_mm: null,
    profile: null,
    from_frame: null,
    to_frame: null,
    y_min_mm: c.u_mm - c.width_mm / 2,
    y_max_mm: c.u_mm + c.width_mm / 2,
    z_min_mm: c.v_mm - c.height_mm / 2,
    z_max_mm: c.v_mm + c.height_mm / 2,
    bound_refs: {},
  };
}

/** The add_member operation that made a hand-placed member ('manual:<seq>'), if any. */
export function placedBy(memberId: string, ops: Operation[]): AddMember | null {
  const m = /^manual:(\d+)$/.exec(memberId);
  if (!m) return null;
  const seq = Number(m[1]);
  const op = ops.find((o) => o.seq === seq && o.kind === 'add_member');
  return op ? ({ ...op.params, kind: 'add_member' } as AddMember) : null;
}

/** Mirror a hand-placed member to the other side of the centre line (y -> -y). Returns null
 * when it lies on the centre line (its mirror is itself). */
export function mirrorOp(op: AddMember): AddMember | null {
  const flip = (v: number | null | undefined) => (v == null ? null : -v);
  if (op.axis === 'y') {
    if (!op.position_mm) return null;
    return { ...op, member_id: null, position_mm: -op.position_mm, bound_refs: {} };
  }
  if (op.y_min_mm == null && op.y_max_mm == null) return null;
  const lo = flip(op.y_max_mm);
  const hi = flip(op.y_min_mm);
  if (lo === op.y_min_mm && hi === op.y_max_mm) return null;
  return { ...op, member_id: null, y_min_mm: lo, y_max_mm: hi, bound_refs: {} };
}

export interface Tick {
  frame: number;
  x: number;
  kind: 'frame' | 'web' | 'bulkhead';
}

/** Frame ruler ticks: every frame, marked web frame or bulkhead where the structure has one. */
export function frameTicks(frames: Frame[], members: Member[]): Tick[] {
  const web = new Set<number>();
  const bhd = new Set<number>();
  for (const m of members) {
    if (m.frame == null) continue;
    if (m.kind === 'bulkhead' && m.plane?.axis === 'x') bhd.add(m.frame);
    else if (m.kind === 'web_frame') web.add(m.frame);
  }
  return frames.map((f) => ({
    frame: f.number,
    x: f.x,
    kind: bhd.has(f.number) ? 'bulkhead' : web.has(f.number) ? 'web' : 'frame',
  }));
}

/** The member a ruler click selects on a frame: bulkhead, web frame, frame, floor, in that
 * order, hull body first. */
export function memberOnFrame(frame: number, members: Member[]): Member | null {
  const order = ['bulkhead', 'web_frame', 'frame', 'floor'];
  const on = members
    .filter((m) => m.frame === frame && order.includes(m.kind) && m.plane?.axis === 'x')
    .sort(
      (a, b) =>
        Number((a.body ?? 'hull') !== 'hull') - Number((b.body ?? 'hull') !== 'hull') ||
        order.indexOf(a.kind) - order.indexOf(b.kind),
    );
  return on[0] ?? members.find((m) => m.frame === frame && order.includes(m.kind)) ?? null;
}

export type Theme = 'light' | 'dark';
const THEME_KEY = 'keel.theme';

/** The saved theme, else the system's. */
export function initialTheme(): Theme {
  try {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved === 'light' || saved === 'dark') return saved;
  } catch {
    // no storage
  }
  return typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-color-scheme: dark)').matches
    ? 'dark'
    : 'light';
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // no storage
  }
}
