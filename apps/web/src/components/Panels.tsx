import type {
  Cutout,
  DetailKind,
  GeneratorParams,
  Member,
  Production,
  Shell,
  Structure,
} from '@keel/schema';
import type { ReactNode } from 'react';
import { mainDimensions, metres } from '../format';
import { BLOCK_COLORS } from '../production';
import { modelStatus, tonnes } from '../status';
import {
  DETAIL_KINDS,
  detailCounts,
  readiness,
  type ReadyCheck,
  type SketchShape,
} from '../workbench';
import { Icon } from './Icons';
import { SpacingInput } from './SpacingInput';

/** Inspector frame (ADR 042): eyebrow, title, lead, body and an optional footer. */
export function Inspector({
  eyebrow,
  title,
  lead,
  children,
  foot,
  onClose,
}: {
  eyebrow: string;
  title: ReactNode;
  lead?: ReactNode;
  children?: ReactNode;
  foot?: ReactNode;
  onClose?: () => void;
}) {
  return (
    <aside className="k-float k-inspector" aria-label="Inspector">
      <div className="k-insp-body">
        <div>
          <div className="k-insp-head">
            <span className="k-eyebrow">{eyebrow}</span>
            {onClose && (
              <button className="k-icon-btn small" aria-label="Close" onClick={onClose}>
                <Icon name="close" size={14} />
              </button>
            )}
          </div>
          <h2 className="k-title">{title}</h2>
          {lead && <p className="k-lead">{lead}</p>}
        </div>
        {children}
      </div>
      {foot && <div className="k-insp-foot">{foot}</div>}
    </aside>
  );
}

export function Section({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <section className="k-section">
      {title && <span className="k-eyebrow">{title}</span>}
      {children}
    </section>
  );
}

export function Row({
  label,
  value,
  swatch,
}: {
  label: ReactNode;
  value: ReactNode;
  swatch?: string;
}) {
  return (
    <div className="k-row">
      <span>
        {swatch && <span className="k-swatch" style={{ background: swatch }} />}
        {label}
      </span>
      <span className="v">{value}</span>
    </div>
  );
}

export function Toggle({
  label,
  checked,
  disabled,
  onChange,
}: {
  label: string;
  checked: boolean;
  disabled?: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="k-field k-toggle">
      <span>{label}</span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
    </label>
  );
}

export function NumberField({
  label,
  value,
  disabled,
  onCommit,
}: {
  label: string;
  value: number | null;
  disabled?: boolean;
  onCommit: (v: number | null) => void;
}) {
  return (
    <label className="k-field">
      <span>{label}</span>
      <SpacingInput label={label} value={value} disabled={!!disabled} onCommit={onCommit} />
    </label>
  );
}

/** Shell workbench: what was read, and its checks. */
export function ShellPanel({ shell, structure }: { shell: Shell; structure: Structure | null }) {
  const d = mainDimensions(shell.bbox);
  const issues = shell.issues.filter((i) => i.severity !== 'info');
  return (
    <>
      <Section title="Main dimensions">
        <div className="k-rows">
          <Row label="Length" value={metres(d.length)} />
          <Row label="Beam" value={metres(d.beam)} />
          <Row label="Depth" value={metres(d.depth)} />
        </div>
      </Section>
      <Section title="Bodies">
        <div className="k-rows">
          {(structure?.bodies ?? []).map((b) => (
            <Row key={b.id} label={b.name} value={b.kind === 'hull' ? 'hull' : 'deckhouse'} />
          ))}
          {!structure && <Row label="Hull" value="reading…" />}
        </div>
      </Section>
      <Section title="Checks">
        <Check
          ok={shell.stats.closed}
          label="Closed solid"
          detail={shell.stats.closed ? 'Watertight skin' : 'Skin has open edges'}
        />
        {issues.length === 0 ? (
          <Check
            ok
            label="No import problems"
            detail={`${shell.stats.face_count} faces, ${shell.stats.surface_area_m2.toFixed(0)} m²`}
          />
        ) : (
          issues.map((i) => <Check key={i.code} ok={false} label={i.message} detail={i.severity} />)
        )}
      </Section>
      <Section title="File">
        <div className="k-rows">
          <Row label="Format" value={shell.format.toUpperCase()} />
          {shell.stats.volume_m3 != null && (
            <Row label="Volume" value={`${shell.stats.volume_m3.toFixed(1)} m³`} />
          )}
          <Row
            label="Import"
            value={`${(shell.import_ms + shell.tessellation_ms).toFixed(0)} ms`}
          />
        </div>
      </Section>
    </>
  );
}

export function Check({
  ok,
  label,
  detail,
  action,
}: {
  ok: boolean;
  label: ReactNode;
  detail?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="k-check">
      <span className={`k-check-mark${ok ? ' ok' : ''}`}>{ok ? '✓' : '!'}</span>
      <span style={{ flex: 1 }}>
        <b>{label}</b>
        {detail && <small>{detail}</small>}
        {action}
      </span>
    </div>
  );
}

/** Structure overview when nothing is selected: members per kind and weight. */
export function StructureSummary({ structure }: { structure: Structure }) {
  const s = modelStatus(structure.members, structure.issues);
  return (
    <>
      <Section title="Model">
        <div className="k-rows">
          <Row label="Members" value={s.members} />
          <Row label="Weight" value={tonnes(s.weightT)} />
        </div>
      </Section>
      {s.problems.length > 0 && (
        <Section title="Needs attention">
          {s.problems.map((p, i) => (
            <Check key={i} ok={false} label={p.text} />
          ))}
        </Section>
      )}
      <Section title="Weight per kind">
        <div className="k-rows">
          {s.byKind.slice(0, 8).map(([k, t]) => (
            <Row key={k} label={KIND_LABEL[k] ?? k} value={tonnes(t)} />
          ))}
        </div>
      </Section>
    </>
  );
}

export const KIND_LABEL: Record<string, string> = {
  shell_plate: 'Shell plating',
  deck_plate: 'Deck plating',
  bulkhead: 'Bulkheads',
  frame: 'Frames',
  web_frame: 'Web frames',
  longitudinal: 'Longitudinals',
  girder: 'Girders',
  tank_top: 'Tank top',
  pillar: 'Pillars',
  wall_plate: 'Wall plating',
  deck_beam: 'Deck beams',
  stiffener: 'Stiffeners',
  floor: 'Floors',
  bracket: 'Brackets',
};

/** Detail workbench: counts per detail kind, the rule that places it, and its settings. */
export function DetailPanel({
  structure,
  members,
  shown,
  highlight,
  busy,
  onShow,
  onHighlight,
  onParams,
}: {
  structure: Structure;
  /** Members the counts are for (the selection, or all). */
  members: Member[];
  shown: ReadonlySet<DetailKind>;
  highlight: DetailKind | null;
  busy: boolean;
  onShow: (k: DetailKind) => void;
  onHighlight: (k: DetailKind | null) => void;
  onParams: (patch: Partial<GeneratorParams>) => void;
}) {
  const counts = detailCounts(members);
  const p = structure.resolved;
  return (
    <>
      <Section title="Details in the model">
        <div className="k-rows">
          {DETAIL_KINDS.map((k) => (
            <button
              key={k.kind}
              className={`k-row${highlight === k.kind ? ' on' : ''}`}
              title={k.rule}
              onClick={() => onHighlight(highlight === k.kind ? null : k.kind)}
            >
              <span>
                <span className="k-swatch round" style={{ background: k.color }} />
                {k.label}
              </span>
              <span className="k-row-end">
                <span className="v">{counts[k.kind]}</span>
                <span
                  role="checkbox"
                  aria-checked={shown.has(k.kind)}
                  aria-label={`Show ${k.label.toLowerCase()}`}
                  tabIndex={0}
                  className="k-eye"
                  onClick={(e) => {
                    e.stopPropagation();
                    onShow(k.kind);
                  }}
                >
                  <Icon name={shown.has(k.kind) ? 'eye' : 'eyeOff'} size={14} />
                </span>
              </span>
            </button>
          ))}
        </div>
        {highlight && (
          <p className="k-note">{DETAIL_KINDS.find((k) => k.kind === highlight)?.rule}</p>
        )}
      </Section>
      {structure.open_penetrations > 0 && (
        <Check
          ok={false}
          label={`${structure.open_penetrations} open slots in watertight bulkheads`}
          detail="Collars close them."
          action={
            <button className="k-link" disabled={busy} onClick={() => onParams({ collars: true })}>
              Add collars
            </button>
          }
        />
      )}
      <Section title="Rules">
        <Toggle
          label="Slots for longitudinals"
          checked={p.slots}
          disabled={busy}
          onChange={(v) => onParams({ slots: v })}
        />
        <Toggle
          label="Collars in watertight bulkheads"
          checked={p.collars}
          disabled={busy}
          onChange={(v) => onParams({ collars: v })}
        />
        {p.collars && (
          <>
            <NumberField
              label="Collar lap (empty = 3t, max 50)"
              value={p.collar_lap_mm ?? null}
              disabled={busy}
              onCommit={(v) => onParams({ collar_lap_mm: v || null })}
            />
            <NumberField
              label="Collar thickness (empty = bulkhead)"
              value={p.collar_thickness_mm ?? null}
              disabled={busy}
              onCommit={(v) => onParams({ collar_thickness_mm: v || null })}
            />
          </>
        )}
        <NumberField
          label="Drain hole radius"
          value={p.drain_hole_radius_mm}
          disabled={busy}
          onCommit={(v) => onParams({ drain_hole_radius_mm: v ?? 0 })}
        />
        <NumberField
          label="Scallop radius"
          value={p.scallop_radius_mm}
          disabled={busy}
          onCommit={(v) => onParams({ scallop_radius_mm: v ?? 0 })}
        />
        <p className="k-lead small">
          Drain holes and scallops at 0 mm are off. Every detail updates with the structure.
        </p>
      </Section>
    </>
  );
}

/** Production workbench: readiness checklist, blocks, plate sizes. */
export function ProductionPanel({
  structure,
  production,
  weights,
  busy,
  onParams,
}: {
  structure: Structure;
  production: Production | null;
  weights: number[];
  busy: boolean;
  onParams: (patch: Partial<GeneratorParams>) => void;
}) {
  const checks = readiness(structure, production);
  const p = structure.resolved;
  const fix = (c: ReadyCheck) =>
    c.fix === 'collars' ? (
      <button className="k-link" disabled={busy} onClick={() => onParams({ collars: true })}>
        Add collars
      </button>
    ) : c.fix === 'split' ? (
      <button className="k-link" disabled={busy} onClick={() => onParams({ split_oversize: true })}>
        Split oversize plates
      </button>
    ) : undefined;
  return (
    <>
      <Section title="Readiness">
        {checks.map((c) => (
          <Check
            key={c.id}
            ok={c.ok}
            label={c.label}
            detail={c.detail}
            action={c.ok ? undefined : fix(c)}
          />
        ))}
      </Section>
      <Section title="Blocks">
        {!production ? (
          <p className="k-lead">Working out plates and blocks…</p>
        ) : (
          <div className="k-rows">
            {production.blocks.map((b, i) => (
              <Row
                key={b.id}
                swatch={BLOCK_COLORS[i % BLOCK_COLORS.length]}
                label={
                  <>
                    {b.name}{' '}
                    <span className="muted">
                      Fr {b.from_frame ?? '–'}–{b.to_frame ?? '–'}
                    </span>
                  </>
                }
                value={tonnes(weights[i] ?? 0)}
              />
            ))}
          </div>
        )}
      </Section>
      <Section title="Plate and block size">
        <NumberField
          label="Plate length"
          value={p.plate_length_mm}
          disabled={busy}
          onCommit={(v) => v != null && onParams({ plate_length_mm: v })}
        />
        <NumberField
          label="Plate width"
          value={p.plate_width_mm}
          disabled={busy}
          onCommit={(v) => v != null && onParams({ plate_width_mm: v })}
        />
        <NumberField
          label="Block length"
          value={p.block_length_mm}
          disabled={busy}
          onCommit={(v) => v != null && onParams({ block_length_mm: v })}
        />
        <Toggle
          label="Split plates wider than stock"
          checked={p.split_oversize}
          disabled={busy}
          onChange={(v) => onParams({ split_oversize: v })}
        />
        {production && (
          <p className="k-lead small">
            {production.plates.filter((x) => x.part === 'shell').length} shell plates,{' '}
            {production.plates.filter((x) => x.part === 'deck').length} deck plates. Seams dark,
            block joints orange; colours per block.
          </p>
        )}
      </Section>
    </>
  );
}

/** Production readiness as a footer: the gate and the badge. */
export function ReadyFoot({
  structure,
  production,
  busy,
  onMark,
}: {
  structure: Structure;
  production: Production | null;
  busy: boolean;
  onMark: () => void;
}) {
  if (structure.production_ready)
    return <div className="k-ready">✓ Production ready. Any change clears this.</div>;
  const open = readiness(structure, production).filter((c) => !c.ok).length;
  return (
    <button className="k-btn primary block" disabled={busy || open > 0} onClick={onMark}>
      {open > 0 ? `${open} checks open` : 'Mark production ready'}
    </button>
  );
}

/** Sketch panel: the shape, its numbers, and what to do with it. */
export function SketchPanel({
  host,
  shape,
  onShape,
  radius,
  onRadius,
  draft,
  onDraft,
  busy,
  onCut,
  onPlate,
}: {
  host: Member | null;
  shape: SketchShape;
  onShape: (s: SketchShape) => void;
  radius: number;
  onRadius: (r: number) => void;
  draft: Cutout | null;
  onDraft: (c: Cutout | null) => void;
  busy: boolean;
  onCut: () => void;
  onPlate: (() => void) | null;
}) {
  const set = (patch: Partial<Cutout>) => draft && onDraft({ ...draft, ...patch });
  const axis = host?.plane?.axis ?? 'x';
  const [u, v] = axis === 'x' ? ['y', 'z'] : axis === 'y' ? ['x', 'z'] : ['x', 'y'];
  return (
    <>
      <div className="k-seg full" role="radiogroup" aria-label="Shape">
        {(
          [
            ['rect', 'Rectangle'],
            ['circle', 'Circle'],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            role="radio"
            aria-checked={shape === id}
            className={shape === id ? 'on' : ''}
            onClick={() => onShape(id)}
          >
            {label}
          </button>
        ))}
      </div>
      {shape === 'rect' && (
        <NumberField label="Corner radius" value={radius} onCommit={(r) => onRadius(r ?? 0)} />
      )}
      {!draft ? (
        <p className="k-note">
          {host
            ? `Drag on the blue plane of ${host.name} to draw. Sizes snap to 10 mm.`
            : 'Select a frame, web frame, bulkhead or deck first, or click a frame in the ruler.'}
        </p>
      ) : (
        <Section title="Shape">
          <NumberField
            label={`Centre ${u}`}
            value={draft.u_mm}
            onCommit={(n) => n != null && set({ u_mm: n })}
          />
          <NumberField
            label={`Centre ${v}`}
            value={draft.v_mm}
            onCommit={(n) => n != null && set({ v_mm: n })}
          />
          <NumberField
            label="Width"
            value={draft.width_mm}
            onCommit={(n) => n && set({ width_mm: n })}
          />
          <NumberField
            label="Height"
            value={draft.height_mm}
            onCommit={(n) => n && set({ height_mm: n })}
          />
          <NumberField
            label="Corner radius"
            value={draft.radius_mm}
            onCommit={(n) => set({ radius_mm: n ?? 0 })}
          />
          <button className="k-btn primary block" disabled={busy || !host} onClick={onCut}>
            Cut out of {host?.name ?? 'member'}
          </button>
          {onPlate && (
            <button className="k-btn block" disabled={busy} onClick={onPlate}>
              Make a plate here
            </button>
          )}
          <button className="k-link" onClick={() => onDraft(null)}>
            Discard
          </button>
        </Section>
      )}
      {host && host.cutouts.length > 0 && (
        <Section title={`Cut-outs in ${host.name}`}>
          <div className="k-rows">
            {host.cutouts.map((c, i) => (
              <Row
                key={i}
                label={
                  c.radius_mm * 2 >= c.width_mm && c.width_mm === c.height_mm
                    ? `Ø ${c.width_mm}`
                    : `${c.width_mm} × ${c.height_mm}`
                }
                value={`${u} ${Math.round(c.u_mm)} · ${v} ${Math.round(c.v_mm)}`}
              />
            ))}
          </div>
        </Section>
      )}
    </>
  );
}
