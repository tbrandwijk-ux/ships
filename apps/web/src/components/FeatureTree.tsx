import type { Member, Shell, Structure } from '@keel/schema';
import { useState } from 'react';
import { mainDimensions, metres } from '../format';
import { countByKind, kindLabel } from './StructureCard';

export type Node = 'shell' | 'grid' | 'structure' | 'rules';

/**
 * Onshape-style feature list: the model's inputs (hull, grid, generator, rules) and its
 * members grouped by kind. Clicking a row opens its properties on the right.
 */
export function FeatureTree({
  shell,
  structure,
  node,
  selected,
  colors,
  onNode,
  onSelect,
}: {
  shell: Shell | null;
  structure: Structure | null;
  node: Node | null;
  selected: string | null;
  colors: Map<string, string> | null;
  onNode: (n: Node) => void;
  onSelect: (id: string) => void;
}) {
  const [open, setOpen] = useState<Set<string>>(new Set());
  const d = shell ? mainDimensions(shell.bbox) : null;
  const toggle = (k: string) =>
    setOpen((s) => {
      const n = new Set(s);
      if (n.has(k)) n.delete(k);
      else n.add(k);
      return n;
    });
  const row = (n: Node, icon: string, label: string, extra?: string) => (
    <button
      className={`tree-row${node === n && !selected ? ' active' : ''}`}
      onClick={() => onNode(n)}
    >
      <span className="tree-icon">{icon}</span>
      <span className="tree-label">{label}</span>
      {extra && <span className="tree-extra">{extra}</span>}
    </button>
  );
  return (
    <nav className="tree" aria-label="Onderdelen">
      {shell && d && row('shell', '◇', 'Romp', `${metres(d.length)}`)}
      {shell && row('grid', '#', 'Grid')}
      {shell && row('structure', '⚙', 'Constructie')}
      {structure && row('rules', '✓', 'Regelcontrole')}
      {structure && (
        <div className="tree-group">
          <div className="tree-heading">Leden</div>
          {countByKind(structure.members).map(([kind, n]) => (
            <div key={kind}>
              <button className="tree-row" onClick={() => toggle(kind)}>
                <span className="tree-icon">{open.has(kind) ? '▾' : '▸'}</span>
                <span className="tree-label">{kindLabel(kind)}</span>
                <span className="tree-extra">{n}</span>
              </button>
              {open.has(kind) &&
                structure.members
                  .filter((m) => m.kind === kind)
                  .map((m) => (
                    <MemberRow
                      key={m.id}
                      member={m}
                      active={m.id === selected}
                      color={colors?.get(m.id) ?? null}
                      onSelect={onSelect}
                    />
                  ))}
            </div>
          ))}
        </div>
      )}
    </nav>
  );
}

function MemberRow({
  member,
  active,
  color,
  onSelect,
}: {
  member: Member;
  active: boolean;
  color: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <button
      className={`tree-row member-row${active ? ' active' : ''}`}
      onClick={() => onSelect(member.id)}
    >
      <span className="tree-icon">
        {color ? <span className="dot" style={{ background: color }} /> : '·'}
      </span>
      <span className="tree-label">{member.name}</span>
      {(member.overridden.length > 0 || member.source === 'manual') && (
        <span className="tree-extra">✎</span>
      )}
    </button>
  );
}
