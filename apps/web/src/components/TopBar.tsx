import type { ReactNode } from 'react';
import { PHASES, type Phase, type PhaseState, type Theme } from '../workbench';
import { Icon } from './Icons';

/** Top bar (ADR 042): brand and file, the five workbenches with their status, undo/redo,
 * Ask Keel, the light/dark switch and the file menu. */
export function TopBar({
  file,
  phase,
  states,
  onPhase,
  hasShell,
  canUndo,
  canRedo,
  onUndo,
  onRedo,
  onAsk,
  askAvailable,
  theme,
  onTheme,
  onOpen,
  onHistory,
  historyOpen,
  busy,
}: {
  file: ReactNode;
  phase: Phase;
  states: Record<Phase, PhaseState>;
  onPhase: (p: Phase) => void;
  hasShell: boolean;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
  onAsk: () => void;
  askAvailable: boolean;
  theme: Theme;
  onTheme: () => void;
  onOpen: () => void;
  onHistory: () => void;
  historyOpen: boolean;
  busy: boolean;
}) {
  return (
    <header className="k-top">
      <span className="k-brand">
        <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M3 8h18l-3 8a4 4 0 0 1-4 3h-4a4 4 0 0 1-4-3L3 8Z" fill="var(--accent)" />
        </svg>
        Keel
      </span>
      <span className="k-doc">{file}</span>
      <nav className="k-phases" aria-label="Workbenches">
        {PHASES.map((p) => (
          <button
            key={p.id}
            className={`k-phase${p.id === phase ? ' on' : ''}`}
            aria-current={p.id === phase ? 'page' : undefined}
            disabled={!hasShell && p.id !== 'shell'}
            onClick={() => onPhase(p.id)}
            title={`${p.label}: ${STATE_LABEL[states[p.id]]}`}
          >
            <span className={`k-dot ${states[p.id]}`} />
            {p.label}
          </button>
        ))}
      </nav>
      <div className="k-top-right">
        {busy && <span className="spinner" aria-label="Working" />}
        <button
          className="k-icon-btn"
          aria-label="Open shell"
          title="Open a shell (STEP or IGES)"
          onClick={onOpen}
        >
          <Icon name="open" />
        </button>
        <button
          className={`k-icon-btn${historyOpen ? ' on' : ''}`}
          aria-label="History"
          title="History and parts"
          disabled={!hasShell}
          onClick={onHistory}
        >
          <Icon name="history" />
        </button>
        <button
          className="k-icon-btn"
          aria-label="Undo"
          title="Undo (⌘Z)"
          disabled={!canUndo}
          onClick={onUndo}
        >
          <Icon name="undo" />
        </button>
        <button
          className="k-icon-btn"
          aria-label="Redo"
          title="Redo (⇧⌘Z)"
          disabled={!canRedo}
          onClick={onRedo}
        >
          <Icon name="redo" />
        </button>
        <button
          className="k-icon-btn"
          aria-label={theme === 'dark' ? 'Light mode' : 'Dark mode'}
          title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
          onClick={onTheme}
        >
          <Icon name={theme === 'dark' ? 'sun' : 'moon'} />
        </button>
        <button
          className="k-btn"
          disabled={!hasShell || !askAvailable}
          title={askAvailable ? 'Ask Keel (⌘K)' : 'The assistant is not configured on this server'}
          onClick={onAsk}
        >
          <Icon name="ai" size={16} />
          Ask Keel <span className="k-kbd">⌘K</span>
        </button>
      </div>
    </header>
  );
}

const STATE_LABEL: Record<PhaseState, string> = {
  ok: 'done',
  warn: 'needs attention',
  todo: 'not started',
};
