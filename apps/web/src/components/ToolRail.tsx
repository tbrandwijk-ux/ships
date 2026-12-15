import { Fragment } from 'react';
import { TOOLS, type Phase, type ToolId } from '../workbench';
import { Icon, type IconName } from './Icons';

const ICON: Record<ToolId, IconName> = {
  select: 'select',
  bulkhead: 'bulkhead',
  long_bulkhead: 'longBulkhead',
  platform: 'platform',
  frame: 'frame',
  longitudinal: 'longitudinal',
  sketch: 'sketch',
  move: 'move',
  copy: 'copy',
  mirror: 'mirror',
  delete: 'delete',
  section: 'section',
  grid: 'grid',
};

/** The floating tool rail of a workbench (ADR 042), with a tooltip and shortcut per tool. */
export function ToolRail({
  phase,
  active,
  on,
  hasSelection,
  disabled,
  onTool,
}: {
  phase: Phase;
  active: ToolId;
  /** Toggles that are on (section, grid). */
  on: ReadonlySet<ToolId>;
  hasSelection: boolean;
  disabled: boolean;
  onTool: (id: ToolId) => void;
}) {
  return (
    <nav className="k-float k-rail" aria-label="Tools">
      {TOOLS[phase].map((group, i) => (
        <Fragment key={i}>
          {i > 0 && <span className="k-rail-sep" />}
          {group.map((t) => (
            <button
              key={t.id}
              className={`k-tool${t.id === active || on.has(t.id) ? ' on' : ''}`}
              aria-label={t.label}
              aria-pressed={t.id === active || on.has(t.id)}
              disabled={disabled || (t.needsSelection && !hasSelection)}
              onClick={() => onTool(t.id)}
            >
              <Icon name={ICON[t.id]} />
              <span className="k-tool-tip" role="tooltip">
                {t.label} <span className="k-kbd">{t.key}</span>
              </span>
            </button>
          ))}
        </Fragment>
      ))}
    </nav>
  );
}
