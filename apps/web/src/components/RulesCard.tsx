import type { DesignCategory, RuleReport } from '@keel/schema';
import type { GridOp } from '../api';
import { STATUS_COLOR, STATUS_LABEL, statusCounts } from '../rules';
import { formatNumber } from '../format';

/** Rule check (ISO 12215-5): on/off, design category, the craft data used, and a summary. */
export function RulesCard({
  report,
  visible,
  busy,
  onToggle,
  onOperation,
}: {
  report: RuleReport | null;
  visible: boolean;
  busy: boolean;
  onToggle: () => void;
  onOperation: (op: GridOp) => void;
}) {
  const counts = report ? statusCounts(report) : null;
  return (
    <div className="card rules">
      <div className="card-title row">
        <span>Regelcontrole</span>
        <label className="toggle">
          <input type="checkbox" checked={visible} onChange={onToggle} /> kleuren
        </label>
      </div>
      {visible && !report && <div className="muted small">Controleren…</div>}
      {visible && report && counts && (
        <>
          <div className="muted small">{report.standard}, metaal, verplaatsingsmodus</div>
          <table className="zones">
            <tbody>
              <tr>
                <td>Ontwerpcategorie</td>
                <td>
                  <select
                    aria-label="Ontwerpcategorie"
                    value={report.params.design_category}
                    disabled={busy}
                    onChange={(e) =>
                      onOperation({
                        kind: 'set_rule_params',
                        params: {
                          ...report.params,
                          design_category: e.target.value as DesignCategory,
                        },
                      })
                    }
                  >
                    <option value="A">A (oceaan)</option>
                    <option value="B">B (zee)</option>
                    <option value="C">C (kust)</option>
                    <option value="D">D (beschut)</option>
                  </select>
                </td>
              </tr>
              <tr>
                <td>LWL · BWL</td>
                <td>
                  {formatNumber(report.basis.lwl_m, 2)} m · {formatNumber(report.basis.bwl_m, 2)} m
                </td>
              </tr>
              <tr>
                <td>Diepgang · Δ</td>
                <td>
                  {formatNumber(report.basis.draft_mm / 1000, 2)} m ·{' '}
                  {formatNumber(report.basis.displacement_t, 1)} t
                </td>
              </tr>
            </tbody>
          </table>
          <div className="kinds">
            {(['fail', 'tight', 'ok'] as const).map((s) => (
              <span
                key={s}
                className="chip"
                style={{ background: STATUS_COLOR[s], color: 'white' }}
                title={`Onderdelen die ${STATUS_LABEL[s]}`}
              >
                {STATUS_LABEL[s]} {counts[s]}
              </span>
            ))}
          </div>
          {report.issues.map((i) => (
            <div key={i.code} className={`issue ${i.severity}`}>
              {i.message}
            </div>
          ))}
        </>
      )}
    </div>
  );
}
