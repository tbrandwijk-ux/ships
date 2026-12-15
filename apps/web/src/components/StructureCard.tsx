import type {
  ConnectionRange,
  ConnectionType,
  GeneratorParams,
  Grid,
  Member,
  Structure,
} from '@keel/schema';
import { useState } from 'react';
import type { GridOp } from '../api';
import { SpacingInput } from './SpacingInput';
import { ListInput } from './ListInput';

const KIND_LABEL: Record<string, string> = {
  shell_plate: 'Shell plating',
  deck_plate: 'Deck plating',
  bulkhead: 'Bulkheads',
  frame: 'Frames',
  web_frame: 'Web frames',
  longitudinal: 'Longitudinals',
  girder: 'Girders',
  tank_top: 'Tank top',
  pillar: 'Pillars',
  wall_plate: 'Deckhouse walls',
  deck_beam: 'Deck beams',
  stiffener: 'Wall stiffeners',
  floor: 'Floors',
  bracket: 'Brackets',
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
        <div className="card-title">Structure</div>
        <p className="muted small">Building structure…</p>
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
      <div className="card-title">Structure</div>
      <table className="zones">
        <tbody>
          <tr>
            <td>Material</td>
            <td colSpan={2}>
              <select
                aria-label="Materiaal"
                value={p.material}
                disabled={busy}
                onChange={(e) => set({ material: e.target.value as GeneratorParams['material'] })}
              >
                <option value="steel">Steel</option>
                <option value="aluminium">Aluminium</option>
              </select>
            </td>
          </tr>
          {structure.bodies.some((b) => b.kind === 'deckhouse') && (
            <tr>
              <td>Deckhouse</td>
              <td colSpan={2}>
                <select
                  aria-label="Deckhouse material"
                  value={p.superstructure_material ?? ''}
                  disabled={busy}
                  onChange={(e) =>
                    set({
                      superstructure_material: (e.target.value ||
                        null) as GeneratorParams['superstructure_material'],
                    })
                  }
                >
                  <option value="">As hull</option>
                  <option value="steel">Steel</option>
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
                  aria-label={`System ${z.name}`}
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
                  <option value="transverse">Transverse</option>
                  <option value="longitudinal">Longitudinal</option>
                </select>
              </td>
            </tr>
          ))}
          {(
            [
              ['deck_connection', 'Frame – deck'],
              ['bottom_connection', 'Frame – bottom'],
            ] as const
          ).map(([key, label]) => (
            <tr key={key}>
              <td>{label}</td>
              <td colSpan={2}>
                <select
                  aria-label={label}
                  value={p[key]}
                  disabled={busy}
                  onChange={(e) => set({ [key]: e.target.value as ConnectionType })}
                >
                  {CONNECTIONS.map(([v, l]) => (
                    <option key={v} value={v}>
                      {l}
                    </option>
                  ))}
                </select>
              </td>
            </tr>
          ))}
          <tr>
            <td>Bracket arm</td>
            <td colSpan={2}>
              <select
                aria-label="Bracket arm"
                value={p.bracket_arm_factor}
                disabled={busy}
                onChange={(e) => set({ bracket_arm_factor: Number(e.target.value) })}
              >
                {[2, 2.5, 3, 3.5, 4].map((f) => (
                  <option key={f} value={f}>
                    {f} × profielhoogte
                  </option>
                ))}
              </select>
            </td>
          </tr>
          <tr>
            <td>Slots for longitudinals</td>
            <td colSpan={2}>
              <label className="check">
                <input
                  type="checkbox"
                  aria-label="Slots for longitudinals"
                  checked={p.slots}
                  disabled={busy}
                  onChange={(e) => set({ slots: e.target.checked })}
                />
                in frames, web frames and floors
              </label>
            </td>
          </tr>
          {(
            [
              ['drain_hole_radius_mm', 'Drain hole R'],
              ['scallop_radius_mm', 'Scallop R'],
            ] as const
          ).map(([key, label]) => (
            <tr key={key}>
              <td>{label}</td>
              <td colSpan={2}>
                <SpacingInput
                  label={label}
                  value={p[key]}
                  placeholder="0 = none"
                  disabled={busy}
                  onCommit={(v) => set({ [key]: v ?? 0 })}
                />
              </td>
            </tr>
          ))}
          <ConnectionRanges
            ranges={p.connection_ranges}
            busy={busy}
            onChange={(connection_ranges) => set({ connection_ranges })}
          />
          <tr>
            <td>Web frame every</td>
            <td colSpan={2}>
              <select
                aria-label="Web frame every"
                value={p.web_frame_every}
                disabled={busy}
                onChange={(e) => set({ web_frame_every: Number(e.target.value) })}
              >
                {[2, 3, 4, 5, 6, 8].map((n) => (
                  <option key={n} value={n}>
                    {n} frames
                  </option>
                ))}
              </select>
            </td>
          </tr>
          <tr>
            <td>Turning frame</td>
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
            <td>Girders y (mm)</td>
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
              ['shell_thickness_mm', 'Shell t (mm)'],
              ['deck_thickness_mm', 'Deck t (mm)'],
              ['bulkhead_thickness_mm', 'Bulkhead t (mm)'],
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
            <td>Add</td>
            <td>
              <select
                aria-label="Kind to add"
                value={addKind}
                disabled={busy}
                onChange={(e) => setAddKind(e.target.value as typeof addKind)}
              >
                <option value="bulkhead">Bulkhead</option>
                <option value="web_frame">Web frame</option>
                <option value="frame">Frame</option>
              </select>
            </td>
            <td>
              <input
                aria-label="On frame"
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
        <div className="muted small">{structure.deleted.length} deleted (undo with ⌘Z)</div>
      )}
      <div className="muted small">
        {r.frame_profile} frames · {r.longitudinal_profile} longitudinals · shell{' '}
        {r.shell_thickness_mm} mm · {structure.compute_ms.toFixed(0)} ms
      </div>
    </div>
  );
}

export const CONNECTIONS: [ConnectionType, string][] = [
  ['bracket', 'Bracket'],
  ['continuous', 'Continuous ring'],
  ['direct', 'Welded direct'],
];

/** Other connection types for a range of frames (high-level parametric edit, ADR 021/022). */
function ConnectionRanges({
  ranges,
  busy,
  onChange,
}: {
  ranges: ConnectionRange[];
  busy: boolean;
  onChange: (r: ConnectionRange[]) => void;
}) {
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [joint, setJoint] = useState<ConnectionRange['joint']>('deck');
  const [type, setType] = useState<ConnectionType>('continuous');
  const label = (t: ConnectionType) => CONNECTIONS.find(([v]) => v === t)?.[1] ?? t;
  return (
    <>
      {ranges.map((r, i) => (
        <tr key={i}>
          <td className="muted">
            Fr {r.from_frame}–{r.to_frame}
          </td>
          <td>
            {r.joint === 'deck' ? 'deck' : 'bottom'}: {label(r.type).toLowerCase()}
          </td>
          <td>
            <button
              className="link"
              disabled={busy}
              onClick={() => onChange(ranges.filter((_, j) => j !== i))}
            >
              ×
            </button>
          </td>
        </tr>
      ))}
      <tr>
        <td>Range</td>
        <td colSpan={2}>
          <span className="range-row">
            <input
              className="num small-num"
              aria-label="From frame"
              placeholder="from"
              value={from}
              onChange={(e) => setFrom(e.target.value)}
            />
            <input
              className="num small-num"
              aria-label="To frame"
              placeholder="to"
              value={to}
              onChange={(e) => setTo(e.target.value)}
            />
            <select
              aria-label="Joint"
              value={joint}
              onChange={(e) => setJoint(e.target.value as ConnectionRange['joint'])}
            >
              <option value="deck">deck</option>
              <option value="bottom">bottom</option>
            </select>
            <select
              aria-label="Type"
              value={type}
              onChange={(e) => setType(e.target.value as ConnectionType)}
            >
              {CONNECTIONS.map(([v, l]) => (
                <option key={v} value={v}>
                  {l}
                </option>
              ))}
            </select>
            <button
              className="link"
              disabled={busy || !from || !to}
              onClick={() => {
                const a = Math.round(Number(from));
                const b = Math.round(Number(to));
                if (!Number.isFinite(a) || !Number.isFinite(b)) return;
                onChange([
                  ...ranges,
                  { from_frame: Math.min(a, b), to_frame: Math.max(a, b), joint, type },
                ]);
                setFrom('');
                setTo('');
              }}
            >
              Add
            </button>
          </span>
        </td>
      </tr>
    </>
  );
}
