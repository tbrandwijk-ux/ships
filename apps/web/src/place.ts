import type { AddMember, Bound, Frame, Member } from '@keel/schema';

/** What to place: a plate or a stiffener (ADR 015). */
export type PlaceKind = 'plate' | 'stiffener';
/** On which plane: a frame (x), a longitudinal plane (y) or a horizontal plane (z). */
export type PlaceAxis = 'x' | 'y' | 'z';

/** The place tool's form; every value is the text in its field. */
export interface PlaceForm {
  kind: PlaceKind;
  axis: PlaceAxis;
  /** Frame number on x, position in mm on y and z. */
  position: string;
  thickness: string;
  profile: string;
  fromFrame: string;
  toFrame: string;
  yMin: string;
  yMax: string;
  zMin: string;
  zMax: string;
  /** Bounds taken from another member (id and name), set by clicking it in the model. */
  refs: Partial<Record<Bound, { id: string; name: string }>>;
  /** The bound waiting for a click on a member, if any. */
  picking: Bound | null;
}

export const EMPTY_FORM: PlaceForm = {
  kind: 'plate',
  axis: 'x',
  position: '',
  thickness: '',
  profile: '',
  fromFrame: '',
  toFrame: '',
  yMin: '',
  yMax: '',
  zMin: '',
  zMax: '',
  refs: {},
  picking: null,
};

/** The plane a member must lie on to give each bound. */
export const BOUND_AXIS: Record<Bound, PlaceAxis> = {
  from_frame: 'x',
  to_frame: 'x',
  y_min: 'y',
  y_max: 'y',
  z_min: 'z',
  z_max: 'z',
};

const AXIS_NAME: Record<PlaceAxis, string> = {
  x: 'transverse (x)',
  y: 'longitudinal (y)',
  z: 'horizontal (z)',
};

/**
 * The form with the clicked member as the bound being picked, or a message why it can't be.
 * ``ids`` are the members under the cursor, nearest first: the nearest one on the right plane
 * wins, so a platform behind see-through plating or between frames can be picked.
 */
export function withRef(form: PlaceForm, members: Member[], ids: string[]): PlaceForm | string {
  const bound = form.picking;
  if (!bound) return form;
  const hits = ids.map((id) => members.find((m) => m.id === id)).filter((m): m is Member => !!m);
  if (hits.length === 0) return 'Click a member.';
  const axis = BOUND_AXIS[bound];
  const member = hits.find((m) => m.plane?.axis === axis) ?? hits[0]!;
  if (member.plane?.axis !== axis)
    return `${member.name} is not on a ${AXIS_NAME[axis]} plane; pick another member.`;
  return {
    ...form,
    refs: { ...form.refs, [bound]: { id: member.id, name: member.name } },
    picking: null,
  };
}

/** Which bounds make sense on a plane: never along the plane's own normal, frames only
 * for members that run fore and aft. */
export function boundsFor(axis: PlaceAxis): { frames: boolean; y: boolean; z: boolean } {
  return { frames: axis !== 'x', y: axis !== 'y', z: axis !== 'z' };
}

/** Name of what the form will place, e.g. "Platform" or "Longitudinal". */
export function placeLabel(kind: PlaceKind, axis: PlaceAxis): string {
  if (kind === 'stiffener') return axis === 'x' ? 'Frame' : 'Longitudinal';
  return { x: 'Bulkhead', y: 'Longitudinal bulkhead', z: 'Platform' }[axis];
}

function num(text: string): number | null {
  const t = text.trim().replace(',', '.');
  if (t === '') return null;
  const v = Number(t);
  return Number.isFinite(v) ? v : NaN;
}

/** The add_member operation for the form, or a message saying what is missing. */
export function toAddMember(form: PlaceForm): AddMember | string {
  const pos = num(form.position);
  if (pos === null) return form.axis === 'x' ? 'Choose a frame.' : 'Choose a position.';
  if (Number.isNaN(pos)) return 'Position is not a number.';
  const values = {
    thickness: num(form.thickness),
    fromFrame: num(form.fromFrame),
    toFrame: num(form.toFrame),
    yMin: num(form.yMin),
    yMax: num(form.yMax),
    zMin: num(form.zMin),
    zMax: num(form.zMax),
  };
  if (Object.values(values).some((v) => Number.isNaN(v))) return 'A value is not a number.';
  const b = boundsFor(form.axis);
  const plate = form.kind === 'plate';
  const round = (v: number | null) => (v === null ? null : Math.round(v));
  return {
    kind: 'add_member',
    member_kind: plate ? 'bulkhead' : form.axis === 'x' ? 'frame' : 'longitudinal',
    member_id: null,
    frame: form.axis === 'x' ? Math.round(pos) : null,
    axis: form.axis === 'x' ? null : form.axis,
    position_mm: form.axis === 'x' ? null : pos,
    thickness_mm: plate ? values.thickness : null,
    web_height_mm: null,
    profile: !plate && form.profile ? form.profile : null,
    from_frame: b.frames ? round(values.fromFrame) : null,
    to_frame: b.frames ? round(values.toFrame) : null,
    y_min_mm: b.y ? values.yMin : null,
    y_max_mm: b.y ? values.yMax : null,
    z_min_mm: b.z ? values.zMin : null,
    z_max_mm: b.z ? values.zMax : null,
    bound_refs: Object.fromEntries(
      Object.entries(form.refs)
        .filter(([bound]) => BOUND_AXIS[bound as Bound] !== form.axis)
        .map(([bound, ref]) => [bound, ref.id]),
    ),
  };
}

/** Position for a click in the model (mm): the nearest frame on x, 10 mm steps on y and z. */
export function pickPosition(
  point: { x: number; y: number; z: number },
  axis: PlaceAxis,
  frames: Frame[],
): string {
  if (axis === 'x') {
    if (frames.length === 0) return '';
    const nearest = frames.reduce((a, b) =>
      Math.abs(b.x - point.x) < Math.abs(a.x - point.x) ? b : a,
    );
    return String(nearest.number);
  }
  return String(Math.round(point[axis] / 10) * 10);
}

/** Axis-aligned box of a member in ship axes, mm (from its mesh). */
export interface MemberBox {
  min: [number, number, number];
  max: [number, number, number];
}

const AXIS_INDEX: Record<PlaceAxis, number> = { x: 0, y: 1, z: 2 };
/** Lower and upper bound on each axis. */
const BOUNDS_ON: Record<PlaceAxis, [Bound, Bound]> = {
  x: ['from_frame', 'to_frame'],
  y: ['y_min', 'y_max'],
  z: ['z_min', 'z_max'],
};
/** Plates that bound a member placed by a click (ADR 034). */
const BOUNDING_KINDS = new Set(['bulkhead', 'deck_plate', 'wall_plate']);
/** A bounding plate must reach the click point within this distance (mm). */
const REACH_MM = 100;

/** What a click would place, shown as a see-through plate under the cursor (ADR 034). */
export interface PlacePreview {
  axis: PlaceAxis;
  /** Position on the plane's own axis, mm (snapped like pickPosition). */
  at: number;
  /** Text for the position field: a frame number on x, mm on y and z. */
  position: string;
  /** Extent of the ghost plate, ship axes mm. */
  min: [number, number, number];
  max: [number, number, number];
  /** Bounds taken from neighbouring plates. */
  refs: PlaceForm['refs'];
  label: string;
}

function fmt(mm: number): string {
  return Math.round(mm).toLocaleString('en-GB');
}

/**
 * Click-to-add (ADR 034): the member a click at ``point`` would place. The position snaps
 * like ``pickPosition``; on every other axis the member runs to the nearest planar plate
 * (bulkhead, deck, deckhouse wall) on either side that reaches the click point, or to the
 * hull. Bounds the user set in the form are kept.
 */
export function previewAt(
  point: { x: number; y: number; z: number },
  form: PlaceForm,
  frames: Frame[],
  members: Member[],
  boxes: ReadonlyMap<string, MemberBox>,
  hull: { min: [number, number, number]; max: [number, number, number] },
): PlacePreview | null {
  const axis = form.axis;
  const position = pickPosition(point, axis, frames);
  if (position === '') return null;
  const at =
    axis === 'x'
      ? (frames.find((f) => String(f.number) === position)?.x ?? point.x)
      : Number(position);
  const p = [point.x, point.y, point.z];
  p[AXIS_INDEX[axis]] = at;
  const min = [...hull.min] as [number, number, number];
  const max = [...hull.max] as [number, number, number];
  min[AXIS_INDEX[axis]] = max[AXIS_INDEX[axis]] = at;
  const refs: PlaceForm['refs'] = {};
  const names: string[] = [];
  for (const b of ['x', 'y', 'z'] as PlaceAxis[]) {
    if (b === axis) continue;
    const i = AXIS_INDEX[b];
    const [lowKey, highKey] = BOUNDS_ON[b];
    let low: Member | null = null;
    let high: Member | null = null;
    for (const m of members) {
      if (m.plane?.axis !== b || !BOUNDING_KINDS.has(m.kind)) continue;
      const box = boxes.get(m.id);
      if (!box) continue;
      const reaches = [0, 1, 2].every(
        (j) => j === i || (box.min[j]! - REACH_MM <= p[j]! && p[j]! <= box.max[j]! + REACH_MM),
      );
      if (!reaches) continue;
      const v = m.plane.position_mm;
      if (v < p[i]! && (!low || v > low.plane!.position_mm)) low = m;
      if (v > p[i]! && (!high || v < high.plane!.position_mm)) high = m;
    }
    const userLow = form.refs[lowKey];
    const userHigh = form.refs[highKey];
    if (userLow) refs[lowKey] = userLow;
    else if (low) {
      refs[lowKey] = { id: low.id, name: low.name };
      min[i] = low.plane!.position_mm;
      names.push(low.name);
    }
    if (userHigh) refs[highKey] = userHigh;
    else if (high) {
      refs[highKey] = { id: high.id, name: high.name };
      max[i] = high.plane!.position_mm;
      names.push(high.name);
    }
  }
  const where = axis === 'x' ? `Fr ${position}` : `${axis} = ${fmt(at)} mm`;
  const label =
    `${placeLabel(form.kind, axis)} ${where}` +
    (names.length > 0 ? ` · to ${names.join(', ')}` : ' · to the hull');
  return { axis, at, position, min, max, refs, label };
}

/** The form a click with ``preview`` places. */
export function withPreview(form: PlaceForm, preview: PlacePreview): PlaceForm {
  return { ...form, position: preview.position, refs: preview.refs, picking: null };
}

/** A position dimension of a member in 3D (ADR 038): a line from the reference to it. */
export interface PositionDim {
  /** Line ends, ship axes mm. */
  from: [number, number, number];
  to: [number, number, number];
  text: string;
  /** What typing a new value changes. */
  field: 'frame' | 'position_mm';
  value: number;
  unit: string;
}

/**
 * Where a planar member sits, measured from its reference: frames from frame 0 (x = 0)
 * along the bottom of the member, longitudinal planes from the centreline, horizontal
 * planes from the baseline (z = 0).
 */
export function positionDim(m: Member, box: MemberBox): PositionDim | null {
  if (!m.plane) return null;
  const at = m.plane.position_mm;
  const c = [0, 1, 2].map((i) => (box.min[i]! + box.max[i]!) / 2) as [number, number, number];
  const mm = `${fmt(at)} mm`;
  if (m.plane.axis === 'x') {
    if (m.frame == null) return null;
    return {
      from: [0, c[1], box.min[2]],
      to: [at, c[1], box.min[2]],
      text: `Fr ${m.frame} · ${mm}`,
      field: 'frame',
      value: m.frame,
      unit: 'Fr',
    };
  }
  if (m.plane.axis === 'y')
    return {
      from: [c[0], 0, c[2]],
      to: [c[0], at, c[2]],
      text: `${mm} off centre`,
      field: 'position_mm',
      value: Math.round(at),
      unit: 'mm',
    };
  return {
    from: [c[0], c[1], 0],
    to: [c[0], c[1], at],
    text: `${mm} above base`,
    field: 'position_mm',
    value: Math.round(at),
    unit: 'mm',
  };
}
