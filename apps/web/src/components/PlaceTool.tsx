import type { Bound, Profile } from '@keel/schema';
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

  /** A bound: a number, or a member picked in the model (its name, with a remove cross). */
  function bound(key: keyof PlaceForm, b: Bound, label: string, placeholder: string) {
    const ref = form.refs[b];
    if (ref)
      return (
        <span className="ref-chip" title="Grens volgt dit onderdeel">
          {ref.name}
          <button
            className="link"
            aria-label={`${label}: onderdeel loslaten`}
            onClick={() => {
              const refs = { ...form.refs };
              delete refs[b];
              set({ refs });
            }}
          >
            ×
          </button>
        </span>
      );
    return (
      <>
        {field(key, label, placeholder)}
        <button
          className={`tool icon-tool${form.picking === b ? ' on' : ''}`}
          aria-label={`${label}: onderdeel aanklikken`}
          title="Klik daarna een onderdeel in het model aan als grens"
          onClick={() => set({ picking: form.picking === b ? null : b })}
        >
          ⌖
        </button>
      </>
    );
  }

  function field(key: keyof PlaceForm, label: string, placeholder = '') {
    return (
      <input
        aria-label={label}
        className="num"
        placeholder={placeholder || label}
        inputMode="decimal"
        value={form[key] as string}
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
        <span className="muted small">
          {form.picking
            ? 'klik een onderdeel aan als grens'
            : 'of klik in het model: plaatst direct'}
        </span>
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
            {bound('fromFrame', 'from_frame', 'Van spant', 'Fr')}
            <span className="muted small">tot Fr</span>
            {bound('toFrame', 'to_frame', 'Tot spant', 'Fr')}
          </div>
        )}
        {b.y && (
          <div className="place-row">
            <span className="muted small">y van</span>
            {bound('yMin', 'y_min', 'y van', 'mm')}
            <span className="muted small">tot</span>
            {bound('yMax', 'y_max', 'y tot', 'mm')}
          </div>
        )}
        {b.z && (
          <div className="place-row">
            <span className="muted small">z van</span>
            {bound('zMin', 'z_min', 'z van', 'mm')}
            <span className="muted small">tot</span>
            {bound('zMax', 'z_max', 'z tot', 'mm')}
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
