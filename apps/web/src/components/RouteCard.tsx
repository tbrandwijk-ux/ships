import type { RouteStep } from '../guide';

/** What a step of the route covers, built or still to come (ADR 020). */
export function RouteCard({ step }: { step: RouteStep }) {
  const ready = step.items.some((i) => i.ready);
  return (
    <div className="card route">
      <p className="route-goal">{step.goal}</p>
      <ul className="route-items">
        {step.items.map((i) => (
          <li key={i.label} className={i.ready ? 'ready' : 'soon'}>
            <span className="route-mark">{i.ready ? '✓' : '○'}</span>
            {i.label}
            {!i.ready && <span className="step-soon">komt nog</span>}
          </li>
        ))}
      </ul>
      {!ready && (
        <p className="muted small">
          Deze stap is nog niet gebouwd. Hij staat hier al zodat je ziet waar de route naartoe gaat.
        </p>
      )}
    </div>
  );
}
