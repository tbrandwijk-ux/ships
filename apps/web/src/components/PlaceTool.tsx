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
  ['x', 'Frame'],
  ['y', 'Longitudinal'],
  ['z', 'Horizontal'],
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
        <span className="ref-chip" title="Bound follows this member">
          {ref.name}
          <button
            className="link"
            aria-label={`${label}: release member`}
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
          aria-label={`${label}: pick member`}
          title="Then click a member in the model as the bound"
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
    <div className="place" role="dialog" aria-label="Add member">
      <div className="seg">
        {(['plate', 'stiffener'] as PlaceKind[]).map((k) => (
          <button
            key={k}
            className={`tool${form.kind === k ? ' on' : ''}`}
            onClick={() => set({ kind: k })}
          >
            {k === 'plate' ? 'Plate' : 'Stiffener'}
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
        <span className="muted small">{form.axis === 'x' ? 'On frame' : `${form.axis} (mm)`}</span>
        {field('position', 'Position', form.axis === 'x' ? 'Fr' : 'mm')}
        <span className="muted small">
          {form.picking ? 'click a member as the bound' : 'or click in the model: adds it at once'}
        </span>
      </div>
      <div className="place-row">
        {form.kind === 'plate' ? (
          <>
            <span className="muted small">Thickness</span>
            {field('thickness', 'Thickness', 'auto')}
          </>
        ) : (
          <>
            <span className="muted small">Profile</span>
            <select
              aria-label="Profile"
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
        <summary className="muted small">Bounds</summary>
        {b.frames && (
          <div className="place-row">
            <span className="muted small">From Fr</span>
            {bound('fromFrame', 'from_frame', 'From frame', 'Fr')}
            <span className="muted small">to Fr</span>
            {bound('toFrame', 'to_frame', 'To frame', 'Fr')}
          </div>
        )}
        {b.y && (
          <div className="place-row">
            <span className="muted small">y from</span>
            {bound('yMin', 'y_min', 'y from', 'mm')}
            <span className="muted small">to</span>
            {bound('yMax', 'y_max', 'y to', 'mm')}
          </div>
        )}
        {b.z && (
          <div className="place-row">
            <span className="muted small">z from</span>
            {bound('zMin', 'z_min', 'z from', 'mm')}
            <span className="muted small">to</span>
            {bound('zMax', 'z_max', 'z to', 'mm')}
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
          Add {placeLabel(form.kind, form.axis).toLowerCase()}
        </button>
        <button className="link" onClick={onClose}>
          Close
        </button>
      </div>
    </div>
  );
}
