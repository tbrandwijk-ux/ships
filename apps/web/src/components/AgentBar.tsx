import type { AgentReply, AgentStatus } from '@keel/schema';
import { useState } from 'react';

interface Props {
  status: AgentStatus | null;
  busy: boolean;
  reply: AgentReply | null;
  onAsk: (prompt: string) => void;
  onDismiss: () => void;
}

/** Prompt bar for the design agent, with its last answer above it. */
export function AgentBar({ status, busy, reply, onAsk, onDismiss }: Props) {
  const [prompt, setPrompt] = useState('');
  const available = status?.available ?? false;

  function submit() {
    const text = prompt.trim();
    if (!text || busy || !available) return;
    onAsk(text);
    setPrompt('');
  }

  return (
    <div className="agent">
      {reply && (
        <div className="card agent-reply" data-testid="agent-reply">
          <div className="row">
            <span className="card-title">Assistent</span>
            <button className="link" onClick={onDismiss} aria-label="Sluiten">
              ×
            </button>
          </div>
          <div className="agent-prompt">{reply.prompt}</div>
          <p className="agent-text">{reply.reply}</p>
          {reply.steps.length > 0 && (
            <details className="agent-steps">
              <summary>
                {reply.operations.length > 0
                  ? `${reply.operations.length} bewerking(en) in het logboek, ongedaan maken met ↶`
                  : 'Niets veranderd'}
              </summary>
              <ul>
                {reply.steps.map((s, i) => (
                  <li key={i} className={s.error ? 'error' : undefined}>
                    {s.tool}: {s.summary}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
      <form
        className="agent-bar"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <input
          type="text"
          value={prompt}
          disabled={!available || busy}
          placeholder={
            available
              ? 'Vraag de assistent, bv. “maak de bodemlangsspanten HP 140x7”'
              : 'AI-assistent niet geconfigureerd'
          }
          title={
            status?.reason ??
            (status?.model ? `${status.model} (${status.region ?? status.provider})` : undefined)
          }
          onChange={(e) => setPrompt(e.target.value)}
        />
        <button className="primary" type="submit" disabled={!available || busy || !prompt.trim()}>
          {busy ? 'Bezig…' : 'Vraag'}
        </button>
      </form>
    </div>
  );
}
