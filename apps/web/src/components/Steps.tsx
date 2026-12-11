import type { Step, StepId } from '../guide';

/**
 * The route from skin model to production, top centre over the model (ADR 019, 020). Steps
 * are grouped by shipbuilding phase; steps not built yet show as "komt nog".
 */
export function Steps({ steps, onStep }: { steps: Step[]; onStep: (id: StepId) => void }) {
  return (
    <ol className="steps" aria-label="Route van romp tot productie">
      {steps.map((s, i) => (
        <li
          key={s.id}
          className={`step ${s.state}${i > 0 && steps[i - 1].phase !== s.phase ? ' phase-start' : ''}`}
        >
          <button
            onClick={() => onStep(s.id)}
            aria-current={s.state === 'current' ? 'step' : undefined}
            title={s.state === 'soon' ? `${s.label}: komt nog` : s.label}
          >
            <span className="step-num">{s.state === 'done' ? '✓' : i + 1}</span>
            <span className="step-text">
              <span className="step-phase">
                {i === 0 || steps[i - 1].phase !== s.phase ? s.phase : '\u00a0'}
              </span>
              {s.label}
              {s.state === 'soon' && <span className="step-soon">komt nog</span>}
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}
