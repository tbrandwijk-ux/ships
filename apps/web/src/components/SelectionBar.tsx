import type { Member, MemberOverride, Profile } from '@keel/schema';
import type { GridOp } from '../api';
import { FIELD_LABEL, keyFields, type KeyField } from '../selection';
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
}: {
  member: Member;
  profiles: Profile[];
  busy: boolean;
  onOperation: (op: GridOp) => void;
  onMore: () => void;
  onClose: () => void;
  /** How many members "Alle" reaches: same kind on the same body (ADR 030). */
  similar?: number;
  scope?: 'one' | 'all';
  onScope?: (s: 'one' | 'all') => void;
}) {
  const override = (changes: Partial<MemberOverride>) =>
    onOperation(
      scope === 'all'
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
  const sameType = profiles.filter((p) => !member.profile || p.type === member.profile.type);

  function field(f: KeyField) {
    if (f === 'profile' && member.profile)
      return (
        <select
          aria-label="Profiel"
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
        value={value[key]}
        disabled={busy}
        onCommit={(v) => {
          if (key === 'corner_radius_mm' || key === 'hole_diameter_mm') override({ [key]: v ?? 0 });
          else if (v == null) return;
          else if (key === 'frame') override({ frame: Math.round(v) });
          else override({ [key]: v });
        }}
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
        <span className="selbar-title">{member.name}</span>
        {member.overridden.length > 0 && <span className="badge">aangepast</span>}
        <button className="selbar-x" aria-label="Selectie opheffen" onClick={onClose}>
          <Icon name="close" size={14} />
        </button>
      </header>
      {fields.length > 0 && similar > 1 && onScope && (
        <div className="selbar-scope" role="radiogroup" aria-label="Wijziging geldt voor">
          <button
            role="radio"
            aria-checked={scope === 'one'}
            className={scope === 'one' ? 'on' : ''}
            onClick={() => onScope('one')}
          >
            Alleen deze
          </button>
          <button
            role="radio"
            aria-checked={scope === 'all'}
            className={scope === 'all' ? 'on' : ''}
            title="Geldt ook voor onderdelen van deze soort die later worden gegenereerd"
            onClick={() => onScope('all')}
          >
            Alle {kindLabel(member.kind).toLowerCase()} ({similar})
          </button>
        </div>
      )}
      {fields.length > 0 ? (
        <div className="selbar-fields">
          {fields.map((f) => (
            <label key={f} className="selbar-field">
              <span>{FIELD_LABEL[f]}</span>
              {field(f)}
            </label>
          ))}
        </div>
      ) : (
        <p className="selbar-note">
          {member.thickness_mm != null ? `Dikte ${member.thickness_mm} mm. ` : ''}Volgt de huid.
        </p>
      )}
      <div className="selbar-actions">
        <button className="selbar-btn" onClick={onMore}>
          Meer
        </button>
        {member.overridden.length > 0 && (
          <button
            className="selbar-btn"
            disabled={busy}
            title="Alle aanpassingen van dit onderdeel terugdraaien"
            onClick={() => onOperation({ kind: 'restore_member', member_id: member.id })}
          >
            Terug naar gegenereerd
          </button>
        )}
      </div>
    </section>
  );
}
