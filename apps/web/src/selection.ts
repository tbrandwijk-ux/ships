import type { Member } from '@keel/schema';
import type { Feature } from './features';

/**
 * Selection context bar (ADR 027): the few fields a user changes most on a member, shown
 * next to the member in the model. Everything else stays behind "Meer" (the full card).
 */
export type KeyField =
  | 'profile'
  | 'thickness_mm'
  | 'web_height_mm'
  | 'corner_radius_mm'
  | 'arm_mm'
  | 'hole_diameter_mm'
  | 'frame'
  | 'position_mm';

/** Plating generated from the skin: thickness shown, not edited here (as in MemberCard). */
const PLATES = new Set(['shell_plate', 'deck_plate', 'wall_plate']);
const TRANSVERSE = new Set(['frame', 'web_frame', 'bulkhead']);
const MAX_FIELDS = 3;

/** Which fields the bar shows for a member, most used first, at most three. */
export function keyFields(m: Member): KeyField[] {
  if (PLATES.has(m.kind)) return [];
  const out: KeyField[] = [];
  const add = (f: KeyField, when: boolean) => {
    if (when && out.length < MAX_FIELDS && !out.includes(f)) out.push(f);
  };
  add('profile', m.profile != null);
  add('thickness_mm', m.profile == null && m.thickness_mm != null);
  add('web_height_mm', m.web_height_mm != null);
  add('corner_radius_mm', m.kind === 'web_frame');
  add('hole_diameter_mm', m.kind === 'floor');
  add('arm_mm', m.arm_mm != null);
  add('frame', TRANSVERSE.has(m.kind) && m.frame != null);
  add('position_mm', !TRANSVERSE.has(m.kind) && m.plane != null && m.plane.axis !== 'x');
  return out;
}

/** Field labels, as in the full card. */
export const FIELD_LABEL: Record<KeyField, string> = {
  profile: 'Profiel',
  thickness_mm: 'Dikte',
  web_height_mm: 'Hoogte',
  corner_radius_mm: 'Hoekradius',
  arm_mm: 'Arm',
  hole_diameter_mm: 'Gaten Ø',
  frame: 'Spant',
  position_mm: 'Positie',
};

/**
 * Calmer feature list: consecutive edits of the same member become one row, so five drags of
 * one web frame read as one feature. Rows never merge across the rollback bar (``head``), so
 * the bar can still sit after any row shown. The merged row keeps the last edit's seq.
 */
export function mergeEdits(features: Feature[], head: number): Feature[] {
  const out: Feature[] = [];
  const counts: number[] = [];
  for (const f of features) {
    const prev = out.at(-1);
    const same =
      prev &&
      prev.icon === 'edit' &&
      f.icon === 'edit' &&
      prev.target.kind === 'member' &&
      f.target.kind === 'member' &&
      prev.target.id === f.target.id &&
      prev.label === f.label &&
      prev.active === f.active &&
      prev.seq > head === f.seq > head;
    if (same) {
      const n = (counts[counts.length - 1] += 1);
      out[out.length - 1] = {
        ...f,
        ai: prev.ai || f.ai,
        detail: `${n} wijzigingen${f.detail ? `, laatste ${f.detail}` : ''}`,
      };
    } else {
      out.push(f);
      counts.push(1);
    }
  }
  return out;
}

/** Members that "Alle van dit soort" reaches (ADR 030): same kind on the same body. */
export function similarTo(m: Member, members: Member[]): Member[] {
  const body = m.body ?? 'hull';
  return members.filter((o) => o.kind === m.kind && (o.body ?? 'hull') === body);
}

/** Parts of a frame ring (ADR 031): what a double click selects together. */
const RING = new Set(['frame', 'web_frame', 'floor', 'deck_beam', 'bracket']);

/** All hull members on the same frame that make up its ring, the clicked one first. */
export function ringOf(m: Member, members: Member[]): Member[] {
  if (m.frame == null || !RING.has(m.kind)) return [m];
  const body = m.body ?? 'hull';
  const ring = members.filter(
    (o) => o.id !== m.id && o.frame === m.frame && RING.has(o.kind) && (o.body ?? 'hull') === body,
  );
  return [m, ...ring];
}

/**
 * Where a dragged transverse member lands: on a frame when within 30 mm of it, else off the
 * nearest frame in 5 mm steps. Shared by the drop and the live label so they always agree.
 */
export function snapToFrame(
  targetX: number,
  frames: { number: number; x: number }[],
): { frame: number; offset: number } | null {
  if (frames.length === 0) return null;
  const nearest = frames.reduce((a, b) =>
    Math.abs(b.x - targetX) < Math.abs(a.x - targetX) ? b : a,
  );
  const off = Math.round((targetX - nearest.x) / 5) * 5;
  return { frame: nearest.number, offset: Math.abs(off) <= 30 ? 0 : off };
}

/** Live label while dragging (ADR 031): "Fr 27", "Fr 27 +120 mm" or "z 1350 mm". */
export function moveLabel(
  axis: 'x' | 'y' | 'z',
  target: number,
  frames: { number: number; x: number }[],
): string {
  if (axis === 'x') {
    const s = snapToFrame(target, frames);
    if (!s) return `x ${Math.round(target)} mm`;
    return s.offset === 0
      ? `Fr ${s.frame}`
      : `Fr ${s.frame} ${s.offset > 0 ? '+' : ''}${s.offset} mm`;
  }
  return `${axis} ${Math.round(target / 10) * 10} mm`;
}

/** Value while dragging a field label (ADR 031): a step per pixel that suits the field. */
export function scrubValue(field: KeyField, start: number, dx: number): number {
  switch (field) {
    case 'thickness_mm':
      return Math.max(1, Math.round((start + dx * 0.1) * 2) / 2);
    case 'frame':
      return Math.round(start + dx / 20);
    case 'position_mm':
      return Math.round((start + dx * 10) / 10) * 10;
    case 'corner_radius_mm':
    case 'hole_diameter_mm':
      return Math.max(0, Math.round((start + dx * 5) / 5) * 5);
    default:
      return Math.max(10, Math.round((start + dx * 5) / 5) * 5);
  }
}
