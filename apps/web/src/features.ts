import type { Member, Operation } from '@keel/schema';
import { countByKind, kindLabel } from './components/StructureCard';

/** What a feature opens when clicked (ADR 018). */
export type FeatureTarget =
  { kind: 'grid' } | { kind: 'structure' } | { kind: 'member'; id: string } | { kind: 'none' };

/** Icon names used by the feature list and the toolbar (see Icons.tsx). */
export type FeatureIcon =
  'grid' | 'generate' | 'plate' | 'stiffener' | 'edit' | 'delete' | 'restore' | 'feature';

export interface Feature {
  seq: number;
  label: string;
  detail: string;
  icon: FeatureIcon;
  ai: boolean;
  /** Applied: before the rollback bar and not undone for good. */
  active: boolean;
  target: FeatureTarget;
}

const PLATE_KINDS = new Set(['bulkhead', 'shell_plate', 'deck_plate', 'wall_plate']);
/** One changed property of an override, short: "frame 30", "+120 mm", "t 8". */
function changeText(key: string, v: unknown): string {
  const n = typeof v === 'number' ? v : NaN;
  switch (key) {
    case 'frame':
      return `frame ${String(v)}`;
    case 'offset_mm':
      return `${n > 0 ? '+' : ''}${n} mm`;
    case 'position_mm':
      return `to ${n} mm`;
    case 'thickness_mm':
      return `t ${n}`;
    case 'web_height_mm':
      return `h ${n}`;
    case 'arm_mm':
      return `arm ${n}`;
    case 'hole_diameter_mm':
      return n ? `holes Ø${n}` : 'no holes';
    case 'corner_radius_mm':
      return `R ${n}`;
    case 'snipe_angle_deg':
      return n ? `snipe ${n}°` : 'no snipe';
    case 'cutouts':
      return Array.isArray(v) ? `${v.length} cut-out${v.length === 1 ? '' : 's'}` : 'cut-outs';
    default:
      return String(v);
  }
}

function str(v: unknown): string {
  return typeof v === 'string' ? v : '';
}

/** The member's name without its current offset ("Web frame Fr 30 +300" -> "Web frame Fr 30"),
 * so every edit of one member reads the same while the detail says what changed. */
function memberName(id: string, members: Map<string, Member>): string {
  return (members.get(id)?.name ?? id).replace(/ [+-]\d+$/, '');
}

function where(p: Record<string, unknown>): string {
  if (p.frame != null) return `frame ${String(p.frame)}`;
  const axis = str(p.axis);
  if (p.position_mm != null) return `${axis || 'plane'} ${String(p.position_mm)} mm`;
  return '';
}

/**
 * The operation log as an Onshape-style feature list: one readable row per operation.
 * Entries replaced by a later operation (discarded) are left out; they can never apply again.
 */
export function toFeatures(ops: Operation[], members: Member[]): Feature[] {
  const byId = new Map(members.map((m) => [m.id, m]));
  return ops
    .filter((o) => !o.discarded)
    .map((o) => {
      const p = o.params;
      const base = { seq: o.seq, ai: o.author === 'ai', active: o.active };
      const id = str(p.member_id);
      switch (o.kind) {
        case 'set_frame_spacing':
          return {
            ...base,
            label: 'Frame spacing',
            detail: `${str(p.zone_id)} ${String(p.spacing_mm ?? '')} mm`.trim(),
            icon: 'grid',
            target: { kind: 'grid' },
          };
        case 'set_longitudinal_spacing':
          return {
            ...base,
            label: 'Longitudinal spacing',
            detail: `${String(p.spacing_mm ?? '')} mm`,
            icon: 'grid',
            target: { kind: 'grid' },
          };
        case 'reset_grid':
          return {
            ...base,
            label: 'Grid default',
            detail: '',
            icon: 'grid',
            target: { kind: 'grid' },
          };
        case 'set_generator_params':
          return {
            ...base,
            label: 'Structure settings',
            detail: '',
            icon: 'generate',
            target: { kind: 'structure' },
          };
        case 'mark_production_ready':
          return {
            ...base,
            label: 'Production ready',
            detail: '',
            icon: 'feature',
            target: { kind: 'none' },
          };
        case 'add_member': {
          const kind = str(p.member_kind);
          const plate = PLATE_KINDS.has(kind);
          return {
            ...base,
            label: plate ? 'Plate' : 'Stiffener',
            detail: where(p),
            icon: plate ? 'plate' : 'stiffener',
            target: id ? { kind: 'member', id } : { kind: 'none' },
          };
        }
        case 'override_member': {
          const changes = Object.entries((p.changes as Record<string, unknown> | undefined) ?? {})
            .filter(([, v]) => v != null)
            .map(([k, v]) => changeText(k, v));
          return {
            ...base,
            label: memberName(id, byId),
            detail: [...new Set(changes)].join(', '),
            icon: 'edit',
            target: { kind: 'member', id },
          };
        }
        case 'override_kind': {
          const changes = Object.entries((p.changes as Record<string, unknown> | undefined) ?? {})
            .filter(([, v]) => v != null)
            .map(([k, v]) => changeText(k, v));
          return {
            ...base,
            label: `All ${kindLabel(str(p.member_kind)).toLowerCase()}`,
            detail: [...new Set(changes)].join(', '),
            icon: 'edit',
            target: { kind: 'none' },
          };
        }
        case 'copy_member_edits': {
          const n = Array.isArray(p.targets) ? p.targets.length : 0;
          return {
            ...base,
            label: `Copy ${memberName(id, byId)}`,
            detail: `to ${n} ${n === 1 ? 'member' : 'members'}`,
            icon: 'edit',
            target: { kind: 'member', id },
          };
        }
        case 'save_template':
          return {
            ...base,
            label: `Template ${str(p.name)}`,
            detail: memberName(id, byId),
            icon: 'feature',
            target: { kind: 'member', id },
          };
        case 'apply_template': {
          const n = Array.isArray(p.targets) ? p.targets.length : 0;
          const first = Array.isArray(p.targets) ? str(p.targets[0]) : '';
          return {
            ...base,
            label: `Template ${str(p.name)}`,
            detail: n === 1 ? memberName(first, byId) : `${n} members`,
            icon: 'edit',
            target: first ? { kind: 'member', id: first } : { kind: 'none' },
          };
        }
        case 'delete_member':
          return {
            ...base,
            label: `Delete ${memberName(id, byId)}`,
            detail: '',
            icon: 'delete',
            target: { kind: 'none' },
          };
        case 'restore_member':
          return {
            ...base,
            label: `Restore ${memberName(id, byId)}`,
            detail: '',
            icon: 'restore',
            target: { kind: 'member', id },
          };
        default:
          return { ...base, label: o.kind, detail: '', icon: 'feature', target: { kind: 'none' } };
      }
    });
}

/** Member kinds as parts groups, with the label used everywhere else. */
export function partGroups(
  members: Member[],
): { kind: string; label: string; members: Member[] }[] {
  return countByKind(members).map(([kind]) => ({
    kind,
    label: kindLabel(kind),
    members: members.filter((m) => m.kind === kind),
  }));
}

/** Members left after hiding single members and whole kinds. */
export function visibleMembers(
  members: Member[],
  hidden: ReadonlySet<string>,
  hiddenKinds: ReadonlySet<string>,
): Member[] {
  if (hidden.size === 0 && hiddenKinds.size === 0) return members;
  return members.filter((m) => !hidden.has(m.id) && !hiddenKinds.has(m.kind));
}
