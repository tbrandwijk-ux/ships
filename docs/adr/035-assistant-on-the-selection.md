# ADR 035: Assistant on the selection, with a preview to keep or undo

Status: accepted (2026-12-14)

## Context

The design agent (ADR 013) only saw the prompt. Users select members first and then want
to say "make these 20 mm higher" (story 6 of the user-story plan). They also need to see
what the agent changed before they accept it.

## Decision

- `AgentRequest.selection` carries the selected member ids: the member plus the extra
  selection (ADR 031), or every member of the kind when "Alle …" is on (ADR 030). The loop
  sends them as a note before the prompt with each member's key fields (`member_row`). The
  system prompt stays stable for caching; it only says that "deze / dit" means that note.
- The prompt bar placeholder names the selection ("Vraag over Webspant Fr 26 en 17
  andere").
- Preview = the real result. The agent's edits are applied as usual; the members they reach
  (`touchedBy` in `apps/web/src/assistant.ts`) are tinted orange and the answer card shows
  Houden / Terugdraaien. Terugdraaien moves the rollback bar (ADR 018) to the log head from
  before the question, so it stays redoable. The preview ends when the user keeps it,
  closes the card or makes another edit.

## Consequences

- No dry-run mode in the geometry service: what is previewed is exactly what is kept.
- Grid and parameter changes reach everything and are not tinted.
