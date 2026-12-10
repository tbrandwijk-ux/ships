import type {
  AgentReply,
  AgentStatus,
  GridView,
  Profile,
  RuleReport,
  Shell,
  Structure,
} from '@keel/schema';
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  applyOperation,
  askAgent,
  fetchAgentStatus,
  fetchDemoShell,
  fetchGrid,
  fetchProfiles,
  fetchRules,
  fetchStructure,
  redo,
  undo,
  uploadShell,
  type GridOp,
} from './api';
import { AgentBar } from './components/AgentBar';
import { FeatureTree, type Node } from './components/FeatureTree';
import type { Axis } from './components/StructureModel';
import { MemberCard } from './components/MemberCard';
import { PlaceTool } from './components/PlaceTool';
import { EMPTY_FORM, pickPosition, withRef, type PlaceForm } from './place';
import { RulesCard } from './components/RulesCard';
import { checksFor, memberColors } from './rules';
import { StructureCard } from './components/StructureCard';
import { GridCard } from './components/GridCard';
import { ShellCard } from './components/ShellCard';
import { mainDimensions, metres } from './format';
import { Viewport } from './components/Viewport';

export function App() {
  const [shell, setShell] = useState<Shell | null>(null);
  const [grid, setGrid] = useState<GridView | null>(null);
  const [showGrid, setShowGrid] = useState(false);
  const [structure, setStructure] = useState<Structure | null>(null);
  const [showStructure, setShowStructure] = useState(true);
  const [selected, setSelected] = useState<string | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [showRules, setShowRules] = useState(false);
  const [rules, setRules] = useState<RuleReport | null>(null);
  const [agent, setAgent] = useState<AgentStatus | null>(null);
  const [agentReply, setAgentReply] = useState<AgentReply | null>(null);
  const [node, setNode] = useState<Node | null>(null);
  const [section, setSection] = useState<number | null>(null);
  const [fit, setFit] = useState(0);
  const [place, setPlace] = useState<PlaceForm | null>(null);
  const [placeError, setPlaceError] = useState<string | null>(null);

  useEffect(() => {
    fetchAgentStatus()
      .then(setAgent)
      .catch(() => setAgent(null));
  }, []);

  useEffect(() => {
    fetchProfiles()
      .then(setProfiles)
      .catch(() => setProfiles([]));
  }, []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  // Show the demo hull on start, unless the user has loaded one in the meantime.
  useEffect(() => {
    let cancelled = false;
    fetchDemoShell()
      .then((s) => {
        if (s && !cancelled) setShell((current) => current ?? s);
      })
      .catch(() => {
        // No demo is fine: the user can still load a hull.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function run<T>(task: () => Promise<T>): Promise<T | undefined> {
    setBusy(true);
    setError(null);
    try {
      return await task();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      return undefined;
    } finally {
      setBusy(false);
    }
  }

  // The structure is always live: it is loaded with the shell and refreshed after every
  // change. Only the latest request may set it (an older, slower answer is dropped).
  const structureSeq = useRef(0);
  const [generating, setGenerating] = useState(false);
  async function refreshStructure(shellId: string) {
    const seq = ++structureSeq.current;
    setGenerating(true);
    try {
      const s = await fetchStructure(shellId);
      if (seq === structureSeq.current) setStructure(s);
    } catch (e) {
      if (seq === structureSeq.current) setError(e instanceof Error ? e.message : String(e));
    } finally {
      if (seq === structureSeq.current) setGenerating(false);
    }
  }

  useEffect(() => {
    if (!shell) return;
    let cancelled = false;
    fetchGrid(shell.id)
      .then((g) => !cancelled && setGrid(g))
      .catch((e: unknown) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
    queueMicrotask(() => void refreshStructure(shell.id));
    return () => {
      cancelled = true;
    };
  }, [shell]);

  // Keep the rule check in step with the structure while it is shown.
  const stateKey = structure?.state_key ?? null;
  useEffect(() => {
    if (!shell || !stateKey || !showRules) return;
    let cancelled = false;
    fetchRules(shell.id)
      .then((r) => !cancelled && setRules(r))
      .catch((e: unknown) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
    return () => {
      cancelled = true;
    };
  }, [shell, stateKey, showRules]);
  const colors = useMemo(
    () => (showRules && rules && rules.state_key === stateKey ? memberColors(rules) : null),
    [showRules, rules, stateKey],
  );

  async function onFile(file: File | undefined) {
    if (!file) return;
    const s = await run(() => uploadShell(file));
    if (s) {
      setGrid(null);
      setStructure(null);
      setSelected(null);
      setRules(null);
      setAgentReply(null);
      setShell(s);
    }
    if (input.current) input.current.value = '';
  }

  async function onOperation(op: GridOp) {
    if (!shell) return;
    const g = await run(() => applyOperation(shell.id, op));
    if (g) setGrid(g);
    // Always refresh, also after a refused edit: a dragged member then snaps back.
    await refreshStructure(shell.id);
  }

  // Place a member by hand (ADR 015), show the structure and select the new member.
  async function onPlace(op: GridOp) {
    if (!shell) return;
    setPlaceError(null);
    let failed: string | null = null;
    const g = await run(() =>
      applyOperation(shell.id, op).catch((e: unknown) => {
        failed = e instanceof Error ? e.message : String(e);
        throw e;
      }),
    );
    if (!g) {
      setError(null);
      setPlaceError(failed);
      return;
    }
    setGrid(g);
    await refreshStructure(shell.id);
    if (g.history) setSelected(`manual:${g.history.total}`);
  }

  async function ask(prompt: string) {
    if (!shell) return;
    const r = await run(() => askAgent(shell.id, prompt));
    if (!r) return;
    setAgentReply(r);
    if (r.operations.length > 0) {
      const g = await run(() => fetchGrid(shell.id));
      if (g) setGrid(g);
    }
    await refreshStructure(shell.id);
  }

  async function history(direction: 'undo' | 'redo') {
    if (!shell || busy) return;
    const g = await run(() => (direction === 'undo' ? undo(shell.id) : redo(shell.id)));
    if (g) setGrid(g);
    await refreshStructure(shell.id);
  }

  // Ctrl/Cmd+Z undo, Ctrl/Cmd+Shift+Z or Ctrl+Y redo (not while typing in a field).
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (!(e.ctrlKey || e.metaKey)) return;
      if ((e.target as HTMLElement).tagName === 'INPUT') return;
      const key = e.key.toLowerCase();
      if (key === 'z' && !e.shiftKey) {
        e.preventDefault();
        void history('undo');
      } else if ((key === 'z' && e.shiftKey) || key === 'y') {
        e.preventDefault();
        void history('redo');
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  const member = structure?.members.find((m) => m.id === selected) ?? null;
  const h = grid?.history;
  const frames = grid?.frames ?? [];
  const moveAxis: Axis | null =
    member &&
    member.plane &&
    (member.body ?? 'hull') === 'hull' &&
    !['shell_plate', 'deck_plate', 'wall_plate'].includes(member.kind)
      ? member.plane.axis
      : null;

  // Drag in the viewport: transverse members snap to frames, the rest to 10 mm.
  function onMove(deltaMm: number) {
    if (!member?.plane) return;
    const target = member.plane.position_mm + deltaMm;
    const changes = {
      frame: null as number | null,
      offset_mm: null as number | null,
      position_mm: null as number | null,
      thickness_mm: null,
      web_height_mm: null,
      profile: null,
      material: null,
    };
    if (member.plane.axis === 'x') {
      if (frames.length === 0) return;
      // Snap to a frame within 30 mm, otherwise stay off the nearest frame by 5 mm steps.
      const nearest = frames.reduce((a, b) =>
        Math.abs(b.x - target) < Math.abs(a.x - target) ? b : a,
      );
      const off = Math.round((target - nearest.x) / 5) * 5;
      changes.frame = nearest.number;
      changes.offset_mm = Math.abs(off) <= 30 ? 0 : off;
    } else {
      changes.position_mm = Math.round(target / 10) * 10;
    }
    void onOperation({ kind: 'override_member', member_id: member.id, changes });
  }

  function toggleSection() {
    if (section != null) return setSection(null);
    if (!shell) return;
    const turning = structure?.resolved.turning_frame;
    const f = frames.find((fr) => fr.number === turning);
    setSection(f ? f.x + 1 : (shell.bbox.min.x + shell.bbox.max.x) / 2);
  }

  const d = shell ? mainDimensions(shell.bbox) : null;
  const panelNode = member ? null : node;

  return (
    <div className="app">
      <header className="toolbar">
        <span className="brand">Keel</span>
        {shell && d && (
          <span className="doc" title={shell.filename}>
            {shell.filename}{' '}
            <span className="muted">
              {metres(d.length)} × {metres(d.beam)}
            </span>
          </span>
        )}
        <span className="sep" />
        <button className="tool" disabled={busy} onClick={() => input.current?.click()}>
          {shell ? 'Andere romp' : 'Romp laden'}
        </button>
        {shell && (
          <button
            className={`tool${showStructure ? ' on' : ''}`}
            onClick={() => setShowStructure(!showStructure)}
            title={showStructure ? 'Alleen de romp tonen' : 'Constructie tonen'}
          >
            Constructie
          </button>
        )}
        {h && (
          <>
            <button
              className="tool icon-tool"
              aria-label="Ongedaan maken"
              title="Ongedaan maken (⌘Z)"
              disabled={busy || !h.can_undo}
              onClick={() => void history('undo')}
            >
              ↶
            </button>
            <button
              className="tool icon-tool"
              aria-label="Opnieuw"
              title="Opnieuw (⇧⌘Z)"
              disabled={busy || !h.can_redo}
              onClick={() => void history('redo')}
            >
              ↷
            </button>
          </>
        )}
        <span className="sep" />
        {shell && (
          <button className="tool" onClick={() => setFit(fit + 1)} title="Passend in beeld">
            Passend
          </button>
        )}
        {grid && (
          <button className={`tool${showGrid ? ' on' : ''}`} onClick={() => setShowGrid(!showGrid)}>
            Grid
          </button>
        )}
        {shell && (
          <button
            className={`tool${section != null ? ' on' : ''}`}
            onClick={toggleSection}
            title="Doorsnede op een spant: toont de echte plaatdiktes"
          >
            Doorsnede
          </button>
        )}
        {section != null && shell && (
          <span className="section-ctl">
            <input
              type="range"
              aria-label="Doorsnede x"
              min={shell.bbox.min.x}
              max={shell.bbox.max.x}
              step={10}
              value={section}
              onChange={(e) => setSection(Number(e.target.value))}
            />
            <span className="muted small">x {Math.round(section)}</span>
          </span>
        )}
        {shell && (
          <button
            className={`tool${place ? ' on' : ''}`}
            disabled={busy && !place}
            onClick={() => {
              setPlaceError(null);
              setPlace(place ? null : EMPTY_FORM);
            }}
            title="Plaat of verstijver met de hand plaatsen"
          >
            Plaatsen
          </button>
        )}
        {structure && (
          <button
            className={`tool${showRules ? ' on' : ''}`}
            onClick={() => setShowRules(!showRules)}
          >
            Regelkleuren
          </button>
        )}
        {(busy || generating) && <span className="spinner" aria-label="Bezig" />}
      </header>
      <div className="main">
        {shell && (
          <FeatureTree
            shell={shell}
            structure={structure}
            node={node}
            selected={selected}
            colors={colors}
            onNode={(n) => {
              setSelected(null);
              setNode(node === n ? null : n);
              if (n === 'rules') setShowRules(true);
            }}
            onSelect={setSelected}
          />
        )}
        <div className="view">
          <Viewport
            meshUrl={shell?.mesh_url ?? null}
            gridLines={showGrid && grid ? grid.lines : null}
            structure={
              showStructure && shell && structure
                ? { shellId: shell.id, members: structure.members }
                : null
            }
            onError={setError}
            selected={selected}
            onSelect={setSelected}
            memberColors={colors}
            sectionMm={section}
            moveAxis={moveAxis}
            onMove={onMove}
            fitSignal={fit}
            onPick={
              place
                ? (p, ids) => {
                    if (!place.picking)
                      return setPlace({ ...place, position: pickPosition(p, place.axis, frames) });
                    const next = withRef(place, structure?.members ?? [], ids);
                    setPlaceError(typeof next === 'string' ? next : null);
                    if (typeof next !== 'string') setPlace(next);
                  }
                : undefined
            }
          />
          {place && (
            <PlaceTool
              form={place}
              onChange={setPlace}
              profiles={profiles}
              busy={busy}
              error={placeError}
              onPlace={(op) => void onPlace(op)}
              onClose={() => setPlace(null)}
            />
          )}
          {!shell && (
            <div className="empty">
              <button className="primary" disabled={busy} onClick={() => input.current?.click()}>
                Romp laden (STEP / IGES)
              </button>
            </div>
          )}
          <div className="bottom">
            {error && <div className="issue error">{error}</div>}
            {shell && (
              <AgentBar
                status={agent}
                busy={busy}
                reply={agentReply}
                onAsk={(p) => void ask(p)}
                onDismiss={() => setAgentReply(null)}
              />
            )}
          </div>
        </div>
        {(member || panelNode) && (
          <aside className="panel">
            {member && (
              <MemberCard
                member={member}
                profiles={profiles}
                busy={busy}
                onOperation={(op) => void onOperation(op)}
                onClose={() => setSelected(null)}
                checks={showRules ? checksFor(rules, member.id) : []}
                frames={frames}
              />
            )}
            {panelNode === 'shell' && shell && <ShellCard shell={shell} />}
            {panelNode === 'grid' && grid && (
              <GridCard
                view={grid}
                busy={busy}
                visible={showGrid}
                onToggle={() => setShowGrid(!showGrid)}
                onOperation={(op) => void onOperation(op)}
              />
            )}
            {panelNode === 'structure' && grid && (
              <StructureCard
                structure={structure}
                grid={grid.grid}
                busy={busy}
                onOperation={(op) => void onOperation(op)}
              />
            )}
            {panelNode === 'rules' && structure && (
              <RulesCard
                report={rules && rules.state_key === stateKey ? rules : null}
                visible={showRules}
                busy={busy}
                onToggle={() => setShowRules(!showRules)}
                onOperation={(op) => void onOperation(op)}
              />
            )}
          </aside>
        )}
      </div>
      <input
        ref={input}
        type="file"
        accept=".step,.stp,.iges,.igs"
        hidden
        data-testid="file-input"
        onChange={(e) => void onFile(e.target.files?.[0])}
      />
    </div>
  );
}
