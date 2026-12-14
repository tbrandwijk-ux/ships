import { useState } from 'react';
import { tonnes, type ModelStatus } from '../status';
import { kindLabel } from './StructureCard';

/**
 * Always-visible verdict on the model (ADR 039), at the left of the status line:
 * "Constructie OK · 0 meldingen · 312 onderdelen · 48,2 t". A click shows the problems and
 * the weight per kind.
 */
export function StatusPill({ status }: { status: ModelStatus }) {
  const [open, setOpen] = useState(false);
  const n = status.problems.length;
  return (
    <span className="status-pill-wrap">
      <button
        className={`status-pill ${status.ok ? (n ? 'warn' : 'ok') : 'bad'}`}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <span className="dot" />
        {status.ok ? 'Constructie OK' : 'Constructie heeft fouten'} · {n}{' '}
        {n === 1 ? 'melding' : 'meldingen'} · {status.members} onderdelen · {tonnes(status.weightT)}{' '}
        {open ? '▾' : '▸'}
      </button>
      {open && (
        <div className="status-pop" role="dialog" aria-label="Status van het model">
          {n === 0 ? (
            <p className="muted small">Geen meldingen.</p>
          ) : (
            <ul className="status-problems">
              {status.problems.map((p, i) => (
                <li key={i} className={p.severity}>
                  {p.text}
                </li>
              ))}
            </ul>
          )}
          <table className="status-weights">
            <tbody>
              {status.byKind.map(([k, t]) => (
                <tr key={k}>
                  <td>{kindLabel(k)}</td>
                  <td>{tonnes(t)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">
            Staalgewicht uit het volume van de solids (staal 7850, aluminium 2700 kg/m³), zonder
            lassen, verf of uitrusting.
          </p>
        </div>
      )}
    </span>
  );
}
