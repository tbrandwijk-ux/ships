import type { GridView } from '@keel/schema';
import type { GridOp } from '../api';
import { SpacingInput } from './SpacingInput';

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
          <input type="checkbox" checked={visible} onChange={onToggle} /> show
        </label>
      </div>
      <table className="zones">
        <thead>
          <tr>
            <th>Zone</th>
            <th>Frames</th>
            <th>Spacing (mm)</th>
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
            <td>Longitudinal (y)</td>
            <td className="muted">vertical</td>
            <td>
              <SpacingInput
                label="Longitudinal spacing y"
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
            <td>Longitudinal (z)</td>
            <td className="muted">horizontal</td>
            <td>
              <SpacingInput
                label="Longitudinal spacing z"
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
          {view.frames.length} frames · {view.compute_ms.toFixed(0)} ms
        </span>
        <button
          className="link"
          disabled={busy}
          onClick={() => onOperation({ kind: 'reset_grid' })}
        >
          Default
        </button>
      </div>
    </div>
  );
}
