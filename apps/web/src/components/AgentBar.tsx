import type { AgentReply, AgentStatus } from '@keel/schema';
import { useState } from 'react';
import { answerPrompt } from '../assistant';

interface Props {
  status: AgentStatus | null;
  busy: boolean;
  reply: AgentReply | null;
  onAsk: (prompt: string) => void;
  onDismiss: () => void;
  placeholder: string;
  /** The answer's edits are shown in the model, tinted, until kept or undone (ADR 035). */
  previewing: boolean;
  onKeep: () => void;
  onUndo: () => void;
}

/** Prompt bar for the design agent, with its last answer above it. */
export function AgentBar({
  status,
  busy,
  reply,
  onAsk,
  onDismiss,
  placeholder,
  previewing,
  onKeep,
  onUndo,
}: Props) {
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
          {reply.checks.length > 0 && (
            <ul className="agent-checks" aria-label="Nagemeten door Keel">
              {reply.checks.map((c, i) => (
                <li key={i} className={c.ok ? 'ok' : 'error'}>
                  {c.ok ? '✓' : '✗'} {c.claim}
                  <span className="muted small"> · {c.detail}</span>
                </li>
              ))}
            </ul>
          )}
          {reply.questions.map((q, i) => (
            <div key={i} className="agent-question">
              <span>{q.question}</span>
              <span className="agent-options">
                {q.options.map((o) => (
                  <button
                    key={o}
                    className="chip"
                    disabled={busy}
                    onClick={() => onAsk(answerPrompt(reply.prompt, q.question, o))}
                  >
                    {o}
                  </button>
                ))}
              </span>
            </div>
          ))}
          {previewing && (
            <div className="agent-preview">
              <span className="muted small">Oranje in het model: wat de assistent wijzigde.</span>
              <span className="sep-flex" />
              <button className="link" onClick={onUndo} disabled={busy}>
                Terugdraaien
              </button>
              <button className="primary" onClick={onKeep} disabled={busy}>
                Houden
              </button>
            </div>
          )}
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
          placeholder={available ? placeholder : 'AI-assistent niet geconfigureerd'}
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
