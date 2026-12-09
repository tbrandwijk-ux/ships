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
import { MemberCard } from './components/MemberCard';
import { RulesCard } from './components/RulesCard';
import { checksFor, memberColors } from './rules';
import { StructureCard } from './components/StructureCard';
import { GridCard } from './components/GridCard';
import { ShellCard } from './components/ShellCard';
import { Viewport } from './components/Viewport';

export function App() {
  const [shell, setShell] = useState<Shell | null>(null);
  const [grid, setGrid] = useState<GridView | null>(null);
  const [showGrid, setShowGrid] = useState(true);
  const [structure, setStructure] = useState<Structure | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [showRules, setShowRules] = useState(false);
  const [rules, setRules] = useState<RuleReport | null>(null);
  const [agent, setAgent] = useState<AgentStatus | null>(null);
  const [agentReply, setAgentReply] = useState<AgentReply | null>(null);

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

  useEffect(() => {
    if (!shell) return;
    let cancelled = false;
    fetchGrid(shell.id)
      .then((g) => !cancelled && setGrid(g))
      .catch((e: unknown) => !cancelled && setError(e instanceof Error ? e.message : String(e)));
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
    // Keep a shown structure in step with the grid and parameters.
    if (g && structure) await generate();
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
    // The agent generated the structure to read it; show it.
    await generate();
  }

  async function generate() {
    if (!shell) return;
    const s = await run(() => fetchStructure(shell.id));
    if (s) {
      setStructure(s);
      setShowGrid(false);
    }
  }

  async function history(direction: 'undo' | 'redo') {
    if (!shell || busy) return;
    const g = await run(() => (direction === 'undo' ? undo(shell.id) : redo(shell.id)));
    if (g) setGrid(g);
    if (g && structure) await generate();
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

  return (
    <div className="app">
      <Viewport
        meshUrl={shell?.mesh_url ?? null}
        gridLines={showGrid && grid ? grid.lines : null}
        structureUrl={structure?.mesh_url ?? null}
        selected={selected}
        onSelect={setSelected}
        memberColors={colors}
      />
      <div className="top-left">
        <span className="brand">Keel</span>
        {shell && <ShellCard shell={shell} />}
        {grid && (
          <GridCard
            view={grid}
            busy={busy}
            visible={showGrid}
            onToggle={() => setShowGrid(!showGrid)}
            onOperation={(op) => void onOperation(op)}
          />
        )}
        {structure && grid && (
          <StructureCard
            structure={structure}
            grid={grid.grid}
            busy={busy}
            onOperation={(op) => void onOperation(op)}
          />
        )}
        {structure && (
          <RulesCard
            report={rules && rules.state_key === stateKey ? rules : null}
            visible={showRules}
            busy={busy}
            onToggle={() => setShowRules(!showRules)}
            onOperation={(op) => void onOperation(op)}
          />
        )}
      </div>
      {member && (
        <div className="top-right">
          <MemberCard
            member={member}
            profiles={profiles}
            busy={busy}
            onOperation={(op) => void onOperation(op)}
            onClose={() => setSelected(null)}
            checks={showRules ? checksFor(rules, member.id) : []}
          />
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
        <div className="row">
          {h && (
            <>
              <button
                className="icon"
                aria-label="Ongedaan maken"
                title="Ongedaan maken (⌘Z)"
                disabled={busy || !h.can_undo}
                onClick={() => void history('undo')}
              >
                ↶
              </button>
              <button
                className="icon"
                aria-label="Opnieuw"
                title="Opnieuw (⇧⌘Z)"
                disabled={busy || !h.can_redo}
                onClick={() => void history('redo')}
              >
                ↷
              </button>
            </>
          )}
          {shell && (
            <button
              className="primary"
              disabled={busy}
              onClick={() => (structure ? setStructure(null) : void generate())}
            >
              {busy && !structure
                ? 'Genereren…'
                : structure
                  ? 'Alleen romp'
                  : 'Genereer constructie'}
            </button>
          )}
          <button className="secondary" disabled={busy} onClick={() => input.current?.click()}>
            {busy && !shell ? 'Bezig…' : shell ? 'Andere romp laden' : 'Romp laden (STEP / IGES)'}
          </button>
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
    </div>
  );
}
