import type { Step, StepId } from '../guide';

/**
 * Next step only (ADR 027, replaces the six-step bar of ADR 019/020): one quiet button at the
 * top of the model that says what to do next. Nothing shows once every built step is done.
 */
export function Steps({ steps, onStep }: { steps: Step[]; onStep: (id: StepId) => void }) {
  const built = steps.filter((s) => s.state !== 'soon');
  const i = built.findIndex((s) => s.state === 'current');
  if (i < 0) return null;
  const s = built[i];
  return (
    <div className="next-step" aria-label="Volgende stap">
      <button onClick={() => onStep(s.id)} aria-current="step">
        <span className="next-step-count">
          Stap {i + 1} van {built.length}
        </span>
        <span className="next-step-label">Volgende: {s.label}</span>
      </button>
    </div>
  );
}
