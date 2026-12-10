import type { AddMember, Frame } from '@keel/schema';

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
};

/** Which bounds make sense on a plane: never along the plane's own normal, frames only
 * for members that run fore and aft. */
export function boundsFor(axis: PlaceAxis): { frames: boolean; y: boolean; z: boolean } {
  return { frames: axis !== 'x', y: axis !== 'y', z: axis !== 'z' };
}

/** Dutch name of what the form will place, e.g. "Platform" or "Langsspant". */
export function placeLabel(kind: PlaceKind, axis: PlaceAxis): string {
  if (kind === 'stiffener') return axis === 'x' ? 'Spant' : 'Langsspant';
  return { x: 'Schot', y: 'Langsschot', z: 'Platform' }[axis];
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
  if (pos === null) return form.axis === 'x' ? 'Kies een spant.' : 'Kies een positie.';
  if (Number.isNaN(pos)) return 'Positie is geen getal.';
  const values = {
    thickness: num(form.thickness),
    fromFrame: num(form.fromFrame),
    toFrame: num(form.toFrame),
    yMin: num(form.yMin),
    yMax: num(form.yMax),
    zMin: num(form.zMin),
    zMax: num(form.zMax),
  };
  if (Object.values(values).some((v) => Number.isNaN(v))) return 'Een waarde is geen getal.';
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
