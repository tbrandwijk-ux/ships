import type { Shell } from '@keel/schema';
import { useEffect, useRef, useState } from 'react';
import { fetchDemoShell, uploadShell } from './api';
import { ShellCard } from './components/ShellCard';
import { Viewport } from './components/Viewport';

export function App() {
  const [shell, setShell] = useState<Shell | null>(null);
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

  async function onFile(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      setShell(await uploadShell(file));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = '';
    }
  }

  return (
    <div className="app">
      <Viewport meshUrl={shell?.mesh_url ?? null} />
      <div className="top-left">
        <span className="brand">Keel</span>
        {shell && <ShellCard shell={shell} />}
      </div>
      <div className="bottom">
        {error && <div className="issue error">{error}</div>}
        <button className="primary" disabled={busy} onClick={() => input.current?.click()}>
          {busy ? 'Bezig…' : shell ? 'Andere romp laden' : 'Romp laden (STEP / IGES)'}
        </button>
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
