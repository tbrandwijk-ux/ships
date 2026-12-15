import type { Member, MemberOverride, Profile } from '@keel/schema';
import { useRef, useState } from 'react';
import type { GridOp } from '../api';
import { FIELD_LABEL, keyFields, scrubValue, type KeyField } from '../selection';
import { Icon } from './Icons';
import { NO_CHANGE } from './MemberCard';
import { SpacingInput } from './SpacingInput';
import { kindLabel } from './StructureCard';

/**
 * Context bar next to the selected member (ADR 027). Only the few fields used most; a change
 * applies at once (undo with Ctrl+Z), there is no OK. "Meer" opens the full card with every
 * detail, copies and templates.
 */
export function SelectionBar({
  member,
  profiles,
  busy,
  onOperation,
  onMore,
  onClose,
  similar = 1,
  scope = 'one',
  onScope,
  others = [],
  onRange,
}: {
  member: Member;
  profiles: Profile[];
  busy: boolean;
  onOperation: (op: GridOp) => void;
  onMore?: () => void;
  onClose?: () => void;
  /** How many members "Alle" reaches: same kind on the same body (ADR 030). */
  similar?: number;
  scope?: 'one' | 'all';
  onScope?: (s: 'one' | 'all') => void;
  /** More selected members (Shift or double click, ADR 031): changes apply to all of them. */
  others?: string[];
  /** Start "copy to a range" (ADR 032); only when the member has changes of its own. */
  onRange?: () => void;
}) {
  const override = (changes: Partial<MemberOverride>) =>
    onOperation(
      others.length > 0
        ? {
            kind: 'override_members',
            member_ids: [member.id, ...others],
            changes: { ...NO_CHANGE, ...changes },
          }
        : scope === 'all'
          ? {
              kind: 'override_kind',
              member_kind: member.kind,
              body: member.body ?? 'hull',
              changes: { ...NO_CHANGE, ...changes },
            }
          : {
              kind: 'override_member',
              member_id: member.id,
              changes: { ...NO_CHANGE, ...changes },
            },
    );
  const fields = keyFields(member);
  // Drag a field's label left or right to change its value (ADR 031); it applies on release.
  const [scrub, setScrub] = useState<{ field: KeyField; value: number } | null>(null);
  const start = useRef<{ x: number; value: number } | null>(null);
  const sameType = profiles.filter((p) => !member.profile || p.type === member.profile.type);

  function commit(key: Exclude<KeyField, 'profile'>, v: number | null) {
    if (key === 'corner_radius_mm' || key === 'hole_diameter_mm') override({ [key]: v ?? 0 });
    else if (v == null) return;
    else if (key === 'frame') override({ frame: Math.round(v) });
    else override({ [key]: v });
  }

  function current(f: KeyField): number | null {
    switch (f) {
      case 'thickness_mm':
        return member.thickness_mm;
      case 'web_height_mm':
        return member.web_height_mm;
      case 'corner_radius_mm':
        return member.corner_radius_mm ?? 0;
      case 'arm_mm':
        return member.arm_mm;
      case 'hole_diameter_mm':
        return member.hole_diameter_mm ?? 0;
      case 'frame':
        return member.frame;
      case 'position_mm':
        return member.plane ? Math.round(member.plane.position_mm) : null;
      default:
        return null;
    }
  }

  /** Pointer handlers that make a label a drag handle for its value. */
  function scrubber(f: KeyField) {
    if (f === 'profile' || busy) return {};
    return {
      onPointerDown: (e: React.PointerEvent<HTMLSpanElement>) => {
        const v = current(f);
        if (v == null) return;
        e.currentTarget.setPointerCapture(e.pointerId);
        start.current = { x: e.clientX, value: v };
        setScrub({ field: f, value: v });
      },
      onPointerMove: (e: React.PointerEvent<HTMLSpanElement>) => {
        if (!start.current) return;
        setScrub({
          field: f,
          value: scrubValue(f, start.current.value, e.clientX - start.current.x),
        });
      },
      onPointerUp: () => {
        const s = start.current;
        start.current = null;
        setScrub(null);
        if (s && scrub && scrub.field === f && scrub.value !== s.value)
          commit(f as Exclude<KeyField, 'profile'>, scrub.value);
      },
    };
  }

  function field(f: KeyField) {
    if (f === 'profile' && member.profile)
      return (
        <select
          aria-label="Profile"
          value={member.profile.designation}
          disabled={busy}
          onChange={(e) => override({ profile: e.target.value })}
        >
          {sameType.map((p) => (
            <option key={p.designation} value={p.designation}>
              {p.designation}
            </option>
          ))}
        </select>
      );
    const value: Record<Exclude<KeyField, 'profile'>, number | null> = {
      thickness_mm: member.thickness_mm,
      web_height_mm: member.web_height_mm,
      corner_radius_mm: member.corner_radius_mm ?? 0,
      arm_mm: member.arm_mm,
      hole_diameter_mm: member.hole_diameter_mm ?? 0,
      frame: member.frame,
      position_mm: member.plane ? Math.round(member.plane.position_mm) : null,
    };
    const key = f as Exclude<KeyField, 'profile'>;
    return (
      <SpacingInput
        label={FIELD_LABEL[f]}
        value={scrub?.field === f ? scrub.value : value[key]}
        disabled={busy}
        onCommit={(v) => commit(key, v)}
      />
    );
  }

  return (
    <section
      className="selbar"
      aria-label={member.name}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      <header className="selbar-head">
        <span className="selbar-title">
          {member.name}
          {others.length > 0 && <span className="selbar-more"> + {others.length} more</span>}
        </span>
        {member.overridden.length > 0 && <span className="badge">edited</span>}
        {onClose && (
          <button className="selbar-x" aria-label="Clear selection" onClick={onClose}>
            <Icon name="close" size={14} />
          </button>
        )}
      </header>
      {fields.length > 0 && similar > 1 && onScope && others.length === 0 && (
        <div className="selbar-scope" role="radiogroup" aria-label="Change applies to">
          <button
            role="radio"
            aria-checked={scope === 'one'}
            className={scope === 'one' ? 'on' : ''}
            onClick={() => onScope('one')}
          >
            Only this one
          </button>
          <button
            role="radio"
            aria-checked={scope === 'all'}
            className={scope === 'all' ? 'on' : ''}
            title="Also applies to members of this kind generated later"
            onClick={() => onScope('all')}
          >
            All {kindLabel(member.kind).toLowerCase()} ({similar})
          </button>
        </div>
      )}
      {fields.length > 0 ? (
        <div className="selbar-fields">
          {fields.map((f) => (
            <label key={f} className="selbar-field">
              <span
                className={f === 'profile' ? undefined : 'scrub'}
                title={f === 'profile' ? undefined : 'Drag left or right to change'}
                {...scrubber(f)}
              >
                {FIELD_LABEL[f]}
              </span>
              {field(f)}
            </label>
          ))}
        </div>
      ) : (
        <p className="selbar-note">
          {member.thickness_mm != null ? `Thickness ${member.thickness_mm} mm. ` : ''}Follows the
          skin.
        </p>
      )}
      <div className="selbar-actions">
        {onMore && (
          <button className="selbar-btn" onClick={onMore}>
            More
          </button>
        )}
        {onRange && others.length === 0 && (
          <button
            className="selbar-btn"
            title="Copy this member's edits to a range of frames"
            onClick={onRange}
          >
            Copy to…
          </button>
        )}
        {member.overridden.length > 0 && others.length === 0 && (
          <button
            className="selbar-btn"
            disabled={busy}
            title="Undo every edit of this member"
            onClick={() => onOperation({ kind: 'restore_member', member_id: member.id })}
          >
            Back to generated
          </button>
        )}
      </div>
    </section>
  );
}
