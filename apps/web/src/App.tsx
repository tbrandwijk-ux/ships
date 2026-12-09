import type { GridView, Shell, Structure } from '@keel/schema';
import { useEffect, useRef, useState } from 'react';
import {
  applyOperation,
  fetchDemoShell,
  fetchGrid,
  fetchStructure,
  uploadShell,
  type GridOp,
} from './api';
import { MemberCard } from './components/MemberCard';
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

  async function onFile(file: File | undefined) {
    if (!file) return;
    const s = await run(() => uploadShell(file));
    if (s) {
      setGrid(null);
      setStructure(null);
      setSelected(null);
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

  async function generate() {
    if (!shell) return;
    const s = await run(() => fetchStructure(shell.id));
    if (s) {
      setStructure(s);
      setShowGrid(false);
    }
  }

  const member = structure?.members.find((m) => m.id === selected) ?? null;

  return (
    <div className="app">
      <Viewport
        meshUrl={shell?.mesh_url ?? null}
        gridLines={showGrid && grid ? grid.lines : null}
        structureUrl={structure?.mesh_url ?? null}
        selected={selected}
        onSelect={setSelected}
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
      </div>
      {member && (
        <div className="top-right">
          <MemberCard member={member} onClose={() => setSelected(null)} />
        </div>
      )}
      <div className="bottom">
        {error && <div className="issue error">{error}</div>}
        <div className="row">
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
