import type { Member, Shell } from '@keel/schema';
import { useState, type MouseEvent } from 'react';
import type { Feature } from '../features';
import type { StepId } from '../guide';
import { partGroups } from '../features';
import { mainDimensions, metres } from '../format';
import { Icon, type IconName } from './Icons';

export type Node = StepId;

/**
 * Left panel in the Onshape layout (ADR 018). Top: the feature list, i.e. the operation log
 * as history, with a rollback bar that can be dragged to any entry. Bottom: the parts list,
 * grouped by kind, with an eye per group and per member.
 */
export function FeaturePanel({
  shell,
  features,
  head,
  members,
  node,
  selected,
  showStructure,
  hidden,
  hiddenKinds,
  onNode,
  onFeature,
  onRollback,
  onSelect,
  onToggleStructure,
  onToggleKind,
  onToggleMember,
  onMemberMenu,
  onFeatureMenu,
  initialParts = false,
  onClose,
}: {
  shell: Shell;
  features: Feature[];
  /** seq of the last applied entry (the rollback bar sits after it). */
  head: number;
  members: Member[];
  node: Node | null;
  selected: string | null;
  showStructure: boolean;
  hidden: ReadonlySet<string>;
  hiddenKinds: ReadonlySet<string>;
  onNode: (n: Node) => void;
  onFeature: (f: Feature) => void;
  onRollback: (seq: number) => void;
  onSelect: (id: string) => void;
  onToggleStructure: () => void;
  onToggleKind: (kind: string) => void;
  onToggleMember: (id: string) => void;
  onMemberMenu: (m: Member, e: MouseEvent) => void;
  onFeatureMenu: (f: Feature, e: MouseEvent) => void;
  /** Open with the parts list unfolded (from the rail's Onderdelen button). */
  initialParts?: boolean;
  /** Fold the panel back to the rail (ADR 027). */
  onClose?: () => void;
}) {
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [dropAt, setDropAt] = useState<number | null>(null);
  // The parts list is folded away until asked for: less on screen at once.
  const [partsOpen, setPartsOpen] = useState(initialParts);
  const d = mainDimensions(shell.bbox);
  const toggle = (k: string) =>
    setOpen((s) => {
      const n = new Set(s);
      if (n.has(k)) n.delete(k);
      else n.add(k);
      return n;
    });

  // Drag the bar onto a row: everything up to and including that row applies.
  const drop = (seq: number) => ({
    onDragOver: (e: React.DragEvent) => {
      e.preventDefault();
      setDropAt(seq);
    },
    onDragLeave: () => setDropAt((s) => (s === seq ? null : s)),
    onDrop: (e: React.DragEvent) => {
      e.preventDefault();
      setDropAt(null);
      if (seq !== head) onRollback(seq);
    },
  });

  const base = (n: Node, icon: IconName, label: string, extra?: string) => (
    <button
      className={`tree-row${node === n && !selected ? ' active' : ''}`}
      onClick={() => onNode(n)}
      {...(n === 'superstructure' ? drop(0) : {})}
    >
      <span className="tree-icon">
        <Icon name={icon} size={15} />
      </span>
      <span className="tree-label">{label}</span>
      {extra && <span className="tree-extra">{extra}</span>}
    </button>
  );

  const bar = (
    <div
      className="rollback"
      draggable
      title="Terugrolbalk: sleep naar een feature om het model tot daar te tonen"
      onDragStart={(e) => e.dataTransfer.setData('text/plain', 'rollback')}
    >
      <span />
    </div>
  );
  const after = features.filter((f) => f.seq > head);

  return (
    <nav className="tree" aria-label="Features en onderdelen">
      <section className="tree-section features">
        <div className="tree-heading row">
          <span>
            Geschiedenis <span className="tree-count">{features.length}</span>
          </span>
          {onClose && (
            <button
              className="tree-close"
              aria-label="Paneel inklappen"
              title="Inklappen"
              onClick={onClose}
            >
              <Icon name="close" size={13} />
            </button>
          )}
        </div>
        {base('shell', 'hull', 'Romp', metres(d.length))}
        {base('grid', 'grid', 'Raster')}
        {base('structure', 'generate', 'Hoofdconstructie')}
        {base('superstructure', 'structure', 'Opbouw')}
        {head === 0 && bar}
        {features.map((f) => (
          <div key={f.seq} className={dropAt === f.seq ? 'drop-target' : undefined}>
            <button
              className={`tree-row feature${f.seq > head ? ' rolled' : ''}${
                f.target.kind === 'member' && f.target.id === selected ? ' active' : ''
              }`}
              onClick={() => onFeature(f)}
              onContextMenu={(e) => {
                e.preventDefault();
                onFeatureMenu(f, e);
              }}
              title={f.detail ? `${f.label}: ${f.detail}` : f.label}
              {...drop(f.seq)}
            >
              <span className="tree-icon">
                <Icon name={f.icon} size={15} />
              </span>
              <span className="tree-label">
                {f.label}
                {f.detail && <span className="tree-detail"> {f.detail}</span>}
              </span>
              {f.ai && (
                <span className="tree-extra ai" title="Door de AI-assistent">
                  <Icon name="ai" size={12} />
                </span>
              )}
            </button>
            {f.seq === head && head > 0 && bar}
          </div>
        ))}
        {features.length === 0 && (
          <p className="tree-empty">
            Nog geen eigen wijzigingen. Alles wat je verandert of toevoegt komt hier onder elkaar,
            zodat je altijd terug kunt.
          </p>
        )}
        {after.length > 0 && (
          <p className="tree-empty">{after.length} feature(s) na de terugrolbalk staan uit.</p>
        )}
      </section>

      <section className={`tree-section parts${partsOpen ? ' open' : ''}`}>
        <button className="tree-heading tree-fold" onClick={() => setPartsOpen(!partsOpen)}>
          <span>{partsOpen ? '▾' : '▸'}</span> Onderdelen{' '}
          <span className="tree-count">{members.length}</span>
          <span className="tree-fold-hint">{partsOpen ? '' : 'tonen, verbergen'}</span>
        </button>
        {partsOpen && (
          <>
            <div className="tree-row">
              <span className="tree-icon">
                <Icon name="structure" size={15} />
              </span>
              <span className="tree-label">Constructie</span>
              <Eye on={showStructure} label="Constructie" onClick={onToggleStructure} />
            </div>
            {partGroups(members).map((g) => {
              const kindOff = hiddenKinds.has(g.kind);
              return (
                <div key={g.kind}>
                  <div className={`tree-row group${kindOff ? ' off' : ''}`}>
                    <button className="tree-toggle" onClick={() => toggle(g.kind)}>
                      <span className="tree-icon">{open.has(g.kind) ? '▾' : '▸'}</span>
                      <span className="tree-label">{g.label}</span>
                      <span className="tree-extra">{g.members.length}</span>
                    </button>
                    <Eye on={!kindOff} label={g.label} onClick={() => onToggleKind(g.kind)} />
                  </div>
                  {open.has(g.kind) &&
                    g.members.map((m) => {
                      const off = kindOff || hidden.has(m.id);
                      return (
                        <div
                          key={m.id}
                          className={`tree-row member-row${m.id === selected ? ' active' : ''}${
                            off ? ' off' : ''
                          }`}
                          onContextMenu={(e) => {
                            e.preventDefault();
                            onMemberMenu(m, e);
                          }}
                        >
                          <button className="tree-toggle" onClick={() => onSelect(m.id)}>
                            <span className="tree-label">{m.name}</span>
                            {(m.overridden.length > 0 || m.source === 'manual') && (
                              <span className="tree-extra">✎</span>
                            )}
                          </button>
                          <Eye on={!off} label={m.name} onClick={() => onToggleMember(m.id)} />
                        </div>
                      );
                    })}
                </div>
              );
            })}
          </>
        )}
      </section>
    </nav>
  );
}

function Eye({ on, label, onClick }: { on: boolean; label: string; onClick: () => void }) {
  return (
    <button
      className={`eye${on ? '' : ' off'}`}
      aria-label={`${label} ${on ? 'verbergen' : 'tonen'}`}
      title={on ? 'Verbergen' : 'Tonen'}
      onClick={onClick}
    >
      <Icon name={on ? 'eye' : 'eyeOff'} size={14} />
    </button>
  );
}
