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
