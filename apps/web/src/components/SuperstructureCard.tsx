import type { GeneratorParams, Structure } from '@keel/schema';
import type { GridOp } from '../api';
import { kindLabel } from './StructureCard';

/** The deckhouses and their structure (ADR 017), with the superstructure material. */
export function SuperstructureCard({
  structure,
  busy,
  onOperation,
  onIsolate,
}: {
  structure: Structure | null;
  busy: boolean;
  onOperation: (op: GridOp) => void;
  /** Show only this body's members, or everything again (null). */
  onIsolate: (bodyId: string | null) => void;
}) {
  if (!structure) return <p className="muted small card">Constructie wordt gegenereerd…</p>;
  const houses = structure.bodies.filter((b) => b.kind === 'deckhouse');
  if (houses.length === 0)
    return (
      <p className="card muted small">
        Geen opbouw gevonden: het model heeft maar één solid. Dekhuizen worden herkend als aparte
        solids in het STEP-bestand.
      </p>
    );
  const p = structure.params;
  return (
    <div className="card">
      <table className="zones">
        <tbody>
          <tr>
            <td>Materiaal</td>
            <td colSpan={2}>
              <select
                aria-label="Materiaal opbouw"
                value={p.superstructure_material ?? ''}
                disabled={busy}
                onChange={(e) =>
                  onOperation({
                    kind: 'set_generator_params',
                    params: {
                      ...p,
                      superstructure_material: (e.target.value ||
                        null) as GeneratorParams['superstructure_material'],
                    },
                  })
                }
              >
                <option value="">Als romp</option>
                <option value="steel">Staal</option>
                <option value="aluminium">Aluminium</option>
              </select>
            </td>
          </tr>
          {houses.map((h) => {
            const ms = structure.members.filter((m) => m.body === h.id);
            const kinds = new Map<string, number>();
            for (const m of ms) kinds.set(m.kind, (kinds.get(m.kind) ?? 0) + 1);
            return (
              <tr key={h.id}>
                <td>{h.label ?? h.name}</td>
                <td className="muted">
                  {[...kinds].map(([k, n]) => `${n} ${kindLabel(k).toLowerCase()}`).join(', ')}
                </td>
                <td>
                  <button className="link" onClick={() => onIsolate(h.id)}>
                    Isoleren
                  </button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <button className="link" onClick={() => onIsolate(null)}>
        Alles tonen
      </button>
    </div>
  );
}
