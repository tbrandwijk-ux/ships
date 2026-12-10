import type { GeneratorParams, Grid, Member, Structure } from '@keel/schema';
import { useState } from 'react';
import type { GridOp } from '../api';
import { SpacingInput } from './SpacingInput';
import { ListInput } from './ListInput';

const KIND_LABEL: Record<string, string> = {
  shell_plate: 'Huid',
  deck_plate: 'Dek',
  bulkhead: 'Schotten',
  frame: 'Spanten',
  web_frame: 'Webspanten',
  longitudinal: 'Langsspanten',
  girder: 'Zaathouten',
  wall_plate: 'Dekhuiswanden',
  deck_beam: 'Dekbalken',
  stiffener: 'Wandverstijvers',
};

export function kindLabel(kind: string): string {
  return KIND_LABEL[kind] ?? kind;
}

/** Counts per member kind, in display order. */
export function countByKind(members: Member[]): [string, number][] {
  const counts = new Map<string, number>();
  for (const m of members) counts.set(m.kind, (counts.get(m.kind) ?? 0) + 1);
  return Object.keys(KIND_LABEL)
    .filter((k) => counts.has(k))
    .map((k) => [k, counts.get(k)!]);
}

export function StructureCard({
  structure,
  grid,
  busy,
  onOperation,
}: {
  structure: Structure | null;
  grid: Grid;
  busy: boolean;
  onOperation: (op: GridOp) => void;
}) {
  if (!structure)
    return (
      <div className="card">
        <div className="card-title">Constructie</div>
        <p className="muted small">Constructie wordt gegenereerd…</p>
      </div>
    );
  return <StructureForm structure={structure} grid={grid} busy={busy} onOperation={onOperation} />;
}

function StructureForm({
  structure,
  grid,
  busy,
  onOperation,
}: {
  structure: Structure;
  grid: Grid;
  busy: boolean;
  onOperation: (op: GridOp) => void;
}) {
  const p = structure.params;
  const r = structure.resolved;
  const [addKind, setAddKind] = useState<'bulkhead' | 'web_frame' | 'frame'>('bulkhead');
  const [addFrame, setAddFrame] = useState('');
  function set(patch: Partial<GeneratorParams>) {
    onOperation({ kind: 'set_generator_params', params: { ...p, ...patch } });
  }
  return (
    <div className="card">
      <div className="card-title">Constructie</div>
      <table className="zones">
        <tbody>
          <tr>
            <td>Materiaal</td>
            <td colSpan={2}>
              <select
                aria-label="Materiaal"
                value={p.material}
                disabled={busy}
                onChange={(e) => set({ material: e.target.value as GeneratorParams['material'] })}
              >
                <option value="steel">Staal</option>
                <option value="aluminium">Aluminium</option>
              </select>
            </td>
          </tr>
          {structure.bodies.some((b) => b.kind === 'deckhouse') && (
            <tr>
              <td>Opbouw</td>
              <td colSpan={2}>
                <select
                  aria-label="Materiaal opbouw"
                  value={p.superstructure_material ?? ''}
                  disabled={busy}
                  onChange={(e) =>
                    set({
                      superstructure_material: (e.target.value ||
                        null) as GeneratorParams['superstructure_material'],
                    })
                  }
                >
                  <option value="">Als romp</option>
                  <option value="steel">Staal</option>
                  <option value="aluminium">Aluminium</option>
                </select>
              </td>
            </tr>
          )}
          {grid.frames.zones.map((z) => (
            <tr key={z.id}>
              <td>{z.name}</td>
              <td colSpan={2}>
                <select
                  aria-label={`Systeem ${z.name}`}
                  value={r.systems[z.id] ?? 'transverse'}
                  disabled={busy}
                  onChange={(e) =>
                    set({
                      systems: {
                        ...p.systems,
                        [z.id]: e.target.value as 'transverse' | 'longitudinal',
                      },
                    })
                  }
                >
                  <option value="transverse">Dwarsgebouwd</option>
                  <option value="longitudinal">Langsgebouwd</option>
                </select>
              </td>
            </tr>
          ))}
          <tr>
            <td>Webspant elke</td>
            <td colSpan={2}>
              <select
                aria-label="Webspant elke"
                value={p.web_frame_every}
                disabled={busy}
                onChange={(e) => set({ web_frame_every: Number(e.target.value) })}
              >
                {[2, 3, 4, 5, 6, 8].map((n) => (
                  <option key={n} value={n}>
                    {n} spanten
                  </option>
                ))}
              </select>
            </td>
          </tr>
          <tr>
            <td>Keerspant</td>
            <td colSpan={2}>
              <SpacingInput
                label="Keerspant"
                value={p.turning_frame ?? null}
                placeholder={`Fr ${r.turning_frame ?? ''} (auto)`}
                disabled={busy}
                onCommit={(v) => set({ turning_frame: v == null ? null : Math.round(v) })}
              />
            </td>
          </tr>
          <tr>
            <td>Zaathouten y (mm)</td>
            <td colSpan={2}>
              <ListInput
                label="Zaathouten"
                value={p.girder_y_mm ?? null}
                placeholder={(r.girder_y_mm ?? []).join('; ')}
                disabled={busy}
                onCommit={(v) => set({ girder_y_mm: v })}
              />
            </td>
          </tr>
          {(
            [
              ['shell_thickness_mm', 'Huid t (mm)'],
              ['deck_thickness_mm', 'Dek t (mm)'],
              ['bulkhead_thickness_mm', 'Schot t (mm)'],
            ] as const
          ).map(([key, label]) => (
            <tr key={key}>
              <td>{label}</td>
              <td colSpan={2}>
                <SpacingInput
                  label={label}
                  value={p[key] ?? null}
                  placeholder={`${r[key] ?? ''} (auto)`}
                  disabled={busy}
                  onCommit={(v) => set({ [key]: v })}
                />
              </td>
            </tr>
          ))}
          <tr>
            <td>Toevoegen</td>
            <td>
              <select
                aria-label="Soort toevoegen"
                value={addKind}
                disabled={busy}
                onChange={(e) => setAddKind(e.target.value as typeof addKind)}
              >
                <option value="bulkhead">Schot</option>
                <option value="web_frame">Webspant</option>
                <option value="frame">Spant</option>
              </select>
            </td>
            <td>
              <input
                aria-label="Op spant"
                className="num"
                placeholder="Fr"
                inputMode="numeric"
                value={addFrame}
                disabled={busy}
                onChange={(e) => setAddFrame(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key !== 'Enter' || addFrame.trim() === '') return;
                  onOperation({
                    kind: 'add_member',
                    member_kind: addKind,
                    member_id: null,
                    frame: Math.round(Number(addFrame)),
                    axis: null,
                    position_mm: null,
                    thickness_mm: null,
                    web_height_mm: null,
                    profile: null,
                    from_frame: null,
                    to_frame: null,
                    y_min_mm: null,
                    y_max_mm: null,
                    z_min_mm: null,
                    z_max_mm: null,
                    bound_refs: {},
                  });
                  setAddFrame('');
                }}
              />
            </td>
          </tr>
        </tbody>
      </table>
      <div className="kinds">
        {countByKind(structure.members).map(([k, n]) => (
          <span key={k} className={`chip ${k}`}>
            {kindLabel(k)} {n}
          </span>
        ))}
      </div>
      {structure.issues
        .filter((i) => i.severity !== 'info')
        .map((i) => (
          <div key={i.code} className={`issue ${i.severity}`}>
            {i.message}
          </div>
        ))}
      {structure.deleted.length > 0 && (
        <div className="muted small">
          {structure.deleted.length} verwijderd (ongedaan maken met ⌘Z)
        </div>
      )}
      <div className="muted small">
        {r.frame_profile} spanten · {r.longitudinal_profile} langs · huid {r.shell_thickness_mm} mm
        · {structure.compute_ms.toFixed(0)} ms
      </div>
    </div>
  );
}
