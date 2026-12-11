import type { Step, StepId } from '../guide';

/** The four workflow steps, top centre over the model (ADR 019). */
export function Steps({ steps, onStep }: { steps: Step[]; onStep: (id: StepId) => void }) {
  return (
    <ol className="steps" aria-label="Werkwijze">
      {steps.map((s, i) => (
        <li key={s.id} className={`step ${s.state}`}>
          <button
            onClick={() => onStep(s.id)}
            aria-current={s.state === 'current' ? 'step' : undefined}
          >
            <span className="step-num">{s.state === 'done' ? '✓' : i + 1}</span>
            {s.label}
          </button>
        </li>
      ))}
    </ol>
  );
}
