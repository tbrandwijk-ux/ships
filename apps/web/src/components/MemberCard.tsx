import { useState } from 'react';
import type { Frame, Member, MemberOverride, MemberTemplate, Profile } from '@keel/schema';
import type { GridOp } from '../api';
import { SpacingInput } from './SpacingInput';
import { copyTargets } from '../copy';
import { CONNECTIONS } from './StructureCard';

const TRANSVERSE = new Set(['frame', 'web_frame', 'bulkhead']);
const PLATES = new Set(['shell_plate', 'deck_plate', 'wall_plate']);
/** Members that can get lightening holes (ADR 024). */
const HOLED = new Set(['floor', 'web_frame']);
export const NO_CHANGE: MemberOverride = {
  frame: null,
  offset_mm: null,
  position_mm: null,
  thickness_mm: null,
  web_height_mm: null,
  profile: null,
  material: null,
  arm_mm: null,
  deck_connection: null,
  bottom_connection: null,
  hole_diameter_mm: null,
  hole_spacing_mm: null,
  corner_radius_mm: null,
  snipe_angle_deg: null,
  snipe_toe_mm: null,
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
  frames = [],
  members = [],
  templates = [],
}: {
  member: Member;
  profiles: Profile[];
  busy: boolean;
  onOperation: (op: GridOp) => void;
  onClose: () => void;
  frames?: Frame[];
  members?: Member[];
  templates?: MemberTemplate[];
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
          {member.arm_mm != null && (
            <tr>
              <td>Arm (mm)</td>
              <td>
                <SpacingInput
                  label="Arm"
                  value={member.arm_mm}
                  disabled={busy}
                  onCommit={(v) => v != null && override({ arm_mm: v })}
                />
              </td>
            </tr>
          )}
          {member.profile && (
            <tr>
              <td>Snipe (°)</td>
              <td>
                <SpacingInput
                  label="Snipe"
                  value={member.snipe_angle_deg ?? 0}
                  disabled={busy}
                  onCommit={(v) => override({ snipe_angle_deg: v ?? 0 })}
                />
              </td>
            </tr>
          )}
          {member.profile && member.snipe_angle_deg != null && (
            <tr>
              <td>Teen (mm)</td>
              <td>
                <SpacingInput
                  label="Teen"
                  value={member.snipe_toe_mm ?? 15}
                  disabled={busy}
                  onCommit={(v) => v != null && override({ snipe_toe_mm: v })}
                />
              </td>
            </tr>
          )}
          {member.kind === 'web_frame' && (
            <tr>
              <td>Hoekradius (mm)</td>
              <td>
                <SpacingInput
                  label="Hoekradius"
                  value={member.corner_radius_mm ?? 0}
                  disabled={busy}
                  onCommit={(v) => override({ corner_radius_mm: v ?? 0 })}
                />
              </td>
            </tr>
          )}
          {HOLED.has(member.kind) && (
            <tr>
              <td>Gaten Ø (mm)</td>
              <td>
                <SpacingInput
                  label="Gatdiameter"
                  value={member.hole_diameter_mm ?? 0}
                  disabled={busy}
                  onCommit={(v) => override({ hole_diameter_mm: v ?? 0 })}
                />
              </td>
            </tr>
          )}
          {HOLED.has(member.kind) && member.hole_diameter_mm != null && (
            <tr>
              <td>Hart op hart (mm)</td>
              <td>
                <SpacingInput
                  label="Hart op hart"
                  value={member.hole_spacing_mm ?? Math.round(2.5 * member.hole_diameter_mm)}
                  disabled={busy}
                  onCommit={(v) => v != null && override({ hole_spacing_mm: v })}
                />
              </td>
            </tr>
          )}
          {(
            [
              ['deck_connection', 'Aan dekbalk', member.deck_connection],
              ['bottom_connection', 'Aan wrang', member.bottom_connection],
            ] as const
          ).map(
            ([field, label, value]) =>
              value != null && (
                <tr key={field}>
                  <td>{label}</td>
                  <td>
                    <select
                      aria-label={label}
                      value={value}
                      disabled={busy}
                      onChange={(e) => override({ [field]: e.target.value as typeof value })}
                    >
                      {CONNECTIONS.map(([v, l]) => (
                        <option key={v} value={v}>
                          {l}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ),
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
          {!TRANSVERSE.has(member.kind) && member.plane && member.plane.axis !== 'x' && (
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
      {editable && (
        <CopyAndTemplates
          member={member}
          members={members}
          templates={templates}
          busy={busy}
          onOperation={onOperation}
        />
      )}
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

/** Distance of a transverse member from its frame (mm), 0 when on the frame. */
function offsetFrom(member: Member, frames: Frame[]): number {
  const f = frames.find((x) => x.number === member.frame);
  if (!f || !member.plane) return 0;
  return Math.round(member.plane.position_mm - f.x);
}

/** Fields that say where a member is; a copy or template carries the rest (ADR 025). */
const PLACE = new Set(['frame', 'offset_mm', 'position_mm']);

function CopyAndTemplates({
  member,
  members,
  templates,
  busy,
  onOperation,
}: {
  member: Member;
  members: Member[];
  templates: MemberTemplate[];
  busy: boolean;
  onOperation: (op: GridOp) => void;
}) {
  const [from, setFrom] = useState<number | null>(member.frame);
  const [to, setTo] = useState<number | null>(member.frame);
  const [name, setName] = useState('');
  const own = templates.filter((t) => t.member_kind === member.kind);
  const [chosen, setChosen] = useState('');
  const detailed = member.overridden.some((f) => !PLACE.has(f));
  const targets =
    from != null && to != null ? copyTargets(member, members, from, to) : ([] as string[]);
  if (!detailed && own.length === 0) return null;
  return (
    <div className="copy-box">
      {detailed && member.frame != null && (
        <div className="range-row">
          <span>Kopieer naar Fr</span>
          <input
            className="num small-num"
            type="number"
            aria-label="Kopieer van spant"
            value={from ?? ''}
            onChange={(e) => setFrom(e.target.value === '' ? null : Number(e.target.value))}
          />
          <span>t/m</span>
          <input
            className="num small-num"
            type="number"
            aria-label="Kopieer tot en met spant"
            value={to ?? ''}
            onChange={(e) => setTo(e.target.value === '' ? null : Number(e.target.value))}
          />
          <button
            className="link"
            disabled={busy || targets.length === 0}
            onClick={() =>
              onOperation({
                kind: 'copy_member_edits',
                member_id: member.id,
                targets: targets as [string, ...string[]],
              })
            }
          >
            Kopieer ({targets.length})
          </button>
        </div>
      )}
      {detailed && (
        <div className="range-row">
          <input
            aria-label="Naam template"
            placeholder="Naam template"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <button
            className="link"
            disabled={busy || name.trim() === ''}
            onClick={() => {
              onOperation({
                kind: 'save_template',
                name: name.trim(),
                member_id: member.id,
                member_kind: member.kind,
              });
              setName('');
            }}
          >
            Opslaan als template
          </button>
        </div>
      )}
      {own.length > 0 && (
        <div className="range-row">
          <select aria-label="Template" value={chosen} onChange={(e) => setChosen(e.target.value)}>
            <option value="">Template kiezen…</option>
            {own.map((t) => (
              <option key={t.name} value={t.name}>
                {t.name}
              </option>
            ))}
          </select>
          <button
            className="link"
            disabled={busy || chosen === ''}
            onClick={() =>
              onOperation({ kind: 'apply_template', name: chosen, targets: [member.id] })
            }
          >
            Toepassen
          </button>
        </div>
      )}
    </div>
  );
}
