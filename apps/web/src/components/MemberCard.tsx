import type { Frame, Member, MemberOverride, Profile, RuleCheck } from '@keel/schema';
import type { GridOp } from '../api';
import { formatNumber } from '../format';
import { QUANTITY_LABEL, QUANTITY_UNIT, STATUS_COLOR } from '../rules';
import { SpacingInput } from './SpacingInput';

const TRANSVERSE = new Set(['frame', 'web_frame', 'bulkhead']);
const PLATES = new Set(['shell_plate', 'deck_plate', 'wall_plate']);
const NO_CHANGE: MemberOverride = {
  frame: null,
  offset_mm: null,
  position_mm: null,
  thickness_mm: null,
  web_height_mm: null,
  profile: null,
  material: null,
};

/**
 * Card for the selected member (progressive disclosure). Every change is an operation in
 * the shared log, so it can be undone and survives regeneration.
 */
export function MemberCard({
  member,
  profiles,
  busy,
  onOperation,
  onClose,
  checks = [],
  frames = [],
}: {
  member: Member;
  profiles: Profile[];
  busy: boolean;
  onOperation: (op: GridOp) => void;
  onClose: () => void;
  checks?: RuleCheck[];
  frames?: Frame[];
}) {
  const material = member.material === 'aluminium' ? 'aluminium' : 'staal';
  const override = (changes: Partial<MemberOverride>) =>
    onOperation({
      kind: 'override_member',
      member_id: member.id,
      changes: { ...NO_CHANGE, ...changes },
    });
  const sameType = profiles.filter((p) => !member.profile || p.type === member.profile.type);
  const editable = !PLATES.has(member.kind);
  return (
    <div className="card member">
      <div className="card-title row">
        <span>
          {member.name}
          {member.source === 'manual' && <span className="badge">handmatig</span>}
          {member.overridden.length > 0 && <span className="badge">aangepast</span>}
        </span>
        <button className="link" onClick={onClose} aria-label="Sluiten">
          ×
        </button>
      </div>
      <table className="zones">
        <tbody>
          {member.profile && (
            <tr>
              <td>Profiel</td>
              <td>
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
              </td>
            </tr>
          )}
          {member.thickness_mm != null && (
            <tr>
              <td>Dikte (mm)</td>
              <td>
                {editable ? (
                  <SpacingInput
                    label="Dikte"
                    value={member.thickness_mm}
                    disabled={busy}
                    onCommit={(v) => v != null && override({ thickness_mm: v })}
                  />
                ) : (
                  member.thickness_mm
                )}
              </td>
            </tr>
          )}
          {member.web_height_mm != null && (
            <tr>
              <td>Hoogte (mm)</td>
              <td>
                <SpacingInput
                  label="Hoogte"
                  value={member.web_height_mm}
                  disabled={busy}
                  onCommit={(v) => v != null && override({ web_height_mm: v })}
                />
              </td>
            </tr>
          )}
          {TRANSVERSE.has(member.kind) && member.frame != null && (
            <tr>
              <td>Spant</td>
              <td>
                <SpacingInput
                  label="Spant"
                  value={member.frame}
                  disabled={busy}
                  onCommit={(v) => v != null && override({ frame: Math.round(v) })}
                />
              </td>
            </tr>
          )}
          {TRANSVERSE.has(member.kind) && member.frame != null && member.plane && (
            <tr>
              <td>Uit spant (mm)</td>
              <td>
                <SpacingInput
                  label="Afstand tot spant"
                  value={offsetFrom(member, frames)}
                  disabled={busy}
                  onCommit={(v) => override({ offset_mm: v ?? 0 })}
                />
              </td>
            </tr>
          )}
          {!TRANSVERSE.has(member.kind) && member.plane && (
            <tr>
              <td>Positie {member.plane.axis} (mm)</td>
              <td>
                <SpacingInput
                  label="Positie"
                  value={Math.round(member.plane.position_mm)}
                  disabled={busy}
                  onCommit={(v) => v != null && override({ position_mm: v })}
                />
              </td>
            </tr>
          )}
          <tr>
            <td>Materiaal</td>
            <td>{material}</td>
          </tr>
          {member.area_m2 != null && (
            <tr>
              <td>Oppervlak</td>
              <td>{member.area_m2.toFixed(2)} m²</td>
            </tr>
          )}
          {member.volume_m3 != null && (
            <tr>
              <td>Gewicht</td>
              <td>{formatWeight(member.volume_m3 * DENSITY[member.material])}</td>
            </tr>
          )}
        </tbody>
      </table>
      {checks.length > 0 && <MemberChecks checks={checks} />}
      {editable && (
        <div className="row small">
          <button
            className="link danger"
            disabled={busy}
            onClick={() => {
              onOperation({ kind: 'delete_member', member_id: member.id });
              onClose();
            }}
          >
            Verwijderen
          </button>
          {member.overridden.length > 0 && (
            <button
              className="link"
              disabled={busy}
              onClick={() => onOperation({ kind: 'restore_member', member_id: member.id })}
            >
              Terug naar gegenereerd
            </button>
          )}
        </div>
      )}
    </div>
  );
}

/** kg/m³. ASSUMPTION: mild steel and 5xxx aluminium. */
const DENSITY: Record<string, number> = { steel: 7850, aluminium: 2700 };

function formatWeight(kg: number): string {
  return kg >= 1000 ? `${(kg / 1000).toFixed(2)} t` : `${kg.toFixed(0)} kg`;
}

/** Rule-check results for one member, with the working behind each number. */
function MemberChecks({ checks }: { checks: RuleCheck[] }) {
  return (
    <div className="checks">
      <div className="muted small">Regelcontrole</div>
      {checks.map((c, i) => (
        <details key={i} className="check">
          <summary>
            <span className="dot" style={{ background: STATUS_COLOR[c.status] }} />
            <span className="check-what">
              {QUANTITY_LABEL[c.quantity]}, {c.location}
            </span>
            <span className="check-num">
              {formatNumber(c.required, 1)} / {formatNumber(c.present, 1)}{' '}
              {QUANTITY_UNIT[c.quantity]} ({Math.round(c.utilisation * 100)}%)
            </span>
          </summary>
          <div className="small">{c.explanation}</div>
          <div className="muted small">{c.rule}</div>
        </details>
      ))}
    </div>
  );
}

/** Distance of a transverse member from its frame (mm), 0 when on the frame. */
function offsetFrom(member: Member, frames: Frame[]): number {
  const f = frames.find((x) => x.number === member.frame);
  if (!f || !member.plane) return 0;
  return Math.round(member.plane.position_mm - f.x);
}
