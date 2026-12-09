import type { GridView } from '@keel/schema';
import { useState } from 'react';
import type { GridOp } from '../api';

function SpacingInput({
  value,
  onCommit,
  disabled,
  label,
}: {
  value: number | null;
  onCommit: (v: number | null) => void;
  disabled: boolean;
  label: string;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? (value == null ? '' : String(value));
  function commit() {
    if (draft == null) return;
    const v = draft.trim() === '' ? null : Number(draft);
    setDraft(null);
    if (v !== value && (v == null || Number.isFinite(v))) onCommit(v);
  }
  return (
    <input
      aria-label={label}
      className="num"
      inputMode="numeric"
      value={shown}
      disabled={disabled}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') (e.target as HTMLInputElement).blur();
        if (e.key === 'Escape') setDraft(null);
      }}
    />
  );
}

/** Frame table per zone and longitudinal spacing. Values in mm. */
export function GridCard({
  view,
  busy,
  visible,
  onToggle,
  onOperation,
}: {
  view: GridView;
  busy: boolean;
  visible: boolean;
  onToggle: () => void;
  onOperation: (op: GridOp) => void;
}) {
  const lt = view.grid.longitudinals;
  return (
    <div className="card">
      <div className="card-title row">
        <span>Grid</span>
        <label className="toggle">
          <input type="checkbox" checked={visible} onChange={onToggle} /> tonen
        </label>
      </div>
      <table className="zones">
        <thead>
          <tr>
            <th>Zone</th>
            <th>Spanten</th>
            <th>Afstand (mm)</th>
          </tr>
        </thead>
        <tbody>
          {view.grid.frames.zones.map((z) => (
            <tr key={z.id}>
              <td>{z.name}</td>
              <td className="muted">
                Fr {z.from_frame} – {z.to_frame}
              </td>
              <td>
                <SpacingInput
                  label={`Spantafstand ${z.name}`}
                  value={z.frame_spacing_mm}
                  disabled={busy}
                  onCommit={(v) =>
                    v != null &&
                    onOperation({ kind: 'set_frame_spacing', zone_id: z.id, spacing_mm: v })
                  }
                />
              </td>
            </tr>
          ))}
          <tr>
            <td>Langs (y)</td>
            <td className="muted">verticaal</td>
            <td>
              <SpacingInput
                label="Langsspantafstand y"
                value={lt.y_spacing_mm}
                disabled={busy}
                onCommit={(v) =>
                  onOperation({
                    kind: 'set_longitudinal_spacing',
                    y_spacing_mm: v,
                    z_spacing_mm: lt.z_spacing_mm,
                  })
                }
              />
            </td>
          </tr>
          <tr>
            <td>Langs (z)</td>
            <td className="muted">horizontaal</td>
            <td>
              <SpacingInput
                label="Langsspantafstand z"
                value={lt.z_spacing_mm}
                disabled={busy}
                onCommit={(v) =>
                  onOperation({
                    kind: 'set_longitudinal_spacing',
                    y_spacing_mm: lt.y_spacing_mm,
                    z_spacing_mm: v,
                  })
                }
              />
            </td>
          </tr>
        </tbody>
      </table>
      <div className="row muted small">
        <span>
          {view.frames.length} spanten · {view.compute_ms.toFixed(0)} ms
        </span>
        <button
          className="link"
          disabled={busy}
          onClick={() => onOperation({ kind: 'reset_grid' })}
        >
          Standaard
        </button>
      </div>
    </div>
  );
}
