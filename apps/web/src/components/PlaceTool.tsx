import type { Profile } from '@keel/schema';
import type { GridOp } from '../api';
import {
  boundsFor,
  placeLabel,
  toAddMember,
  type PlaceAxis,
  type PlaceForm,
  type PlaceKind,
} from '../place';

const AXES: [PlaceAxis, string][] = [
  ['x', 'Spant'],
  ['y', 'Langs'],
  ['z', 'Horizontaal'],
];

/**
 * Place a plate or stiffener by hand (ADR 015). A small popover under the toolbar: pick
 * what and on which plane, then type a position or click in the model. The new member is
 * an ordinary member: same properties, drag and feature-tree entry as generated ones.
 */
export function PlaceTool({
  form,
  onChange,
  profiles,
  busy,
  error,
  onPlace,
  onClose,
}: {
  form: PlaceForm;
  onChange: (form: PlaceForm) => void;
  profiles: Profile[];
  busy: boolean;
  error: string | null;
  onPlace: (op: GridOp) => void;
  onClose: () => void;
}) {
  const set = (patch: Partial<PlaceForm>) => onChange({ ...form, ...patch });
  const b = boundsFor(form.axis);
  const op = toAddMember(form);
  const message = typeof op === 'string' ? op : null;

  function field(key: keyof PlaceForm, label: string, placeholder = '') {
    return (
      <input
        aria-label={label}
        className="num"
        placeholder={placeholder || label}
        inputMode="decimal"
        value={form[key]}
        disabled={busy}
        onChange={(e) => set({ [key]: e.target.value })}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && typeof op !== 'string') onPlace(op);
          if (e.key === 'Escape') onClose();
        }}
      />
    );
  }

  return (
    <div className="place" role="dialog" aria-label="Plaatsen">
      <div className="seg">
        {(['plate', 'stiffener'] as PlaceKind[]).map((k) => (
          <button
            key={k}
            className={`tool${form.kind === k ? ' on' : ''}`}
            onClick={() => set({ kind: k })}
          >
            {k === 'plate' ? 'Plaat' : 'Verstijver'}
          </button>
        ))}
        <span className="sep" />
        {AXES.map(([a, label]) => (
          <button
            key={a}
            className={`tool${form.axis === a ? ' on' : ''}`}
            onClick={() => set({ axis: a, position: '' })}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="place-row">
        <span className="muted small">{form.axis === 'x' ? 'Op spant' : `${form.axis} (mm)`}</span>
        {field('position', 'Positie', form.axis === 'x' ? 'Fr' : 'mm')}
        <span className="muted small">of klik in het model</span>
      </div>
      <div className="place-row">
        {form.kind === 'plate' ? (
          <>
            <span className="muted small">Dikte</span>
            {field('thickness', 'Dikte', 'auto')}
          </>
        ) : (
          <>
            <span className="muted small">Profiel</span>
            <select
              aria-label="Profiel"
              value={form.profile}
              disabled={busy}
              onChange={(e) => set({ profile: e.target.value })}
            >
              <option value="">auto</option>
              {profiles.map((p) => (
                <option key={p.designation} value={p.designation}>
                  {p.designation}
                </option>
              ))}
            </select>
          </>
        )}
      </div>
      <details className="place-bounds">
        <summary className="muted small">Begrenzen</summary>
        {b.frames && (
          <div className="place-row">
            <span className="muted small">Van Fr</span>
            {field('fromFrame', 'Van spant', 'Fr')}
            <span className="muted small">tot Fr</span>
            {field('toFrame', 'Tot spant', 'Fr')}
          </div>
        )}
        {b.y && (
          <div className="place-row">
            <span className="muted small">y van</span>
            {field('yMin', 'y van', 'mm')}
            <span className="muted small">tot</span>
            {field('yMax', 'y tot', 'mm')}
          </div>
        )}
        {b.z && (
          <div className="place-row">
            <span className="muted small">z van</span>
            {field('zMin', 'z van', 'mm')}
            <span className="muted small">tot</span>
            {field('zMax', 'z tot', 'mm')}
          </div>
        )}
      </details>
      {error && <div className="issue error">{error}</div>}
      <div className="place-row">
        <button
          className="primary"
          disabled={busy || message !== null}
          title={message ?? undefined}
          onClick={() => typeof op !== 'string' && onPlace(op)}
        >
          {placeLabel(form.kind, form.axis)} plaatsen
        </button>
        <button className="link" onClick={onClose}>
          Sluiten
        </button>
      </div>
    </div>
  );
}
