# ADR 036: Assistant asks with clickable answers, Keel re-measures its claims

Status: accepted (2026-12-14)

## Context

Research into CutWise CAD AI (2026-12-14, see project notes) showed two habits worth
copying: the AI asks short questions with answers to click instead of guessing, and the app
verifies what the AI claims ("8 holes Ø6") after running its steps. Thomas asked to add
this to the assistant (one command bus for AI and buttons).

## Decision

- Keel already has one command bus: the agent edits only through `apply_operations`, the
  same `VesselOperation` log as every button (ADR 013, 018). Nothing new is needed there.
- New tool `clarify`: 1-3 questions with up to 4 answers each (`AgentReply.questions`). A
  click sends a new ask with the earlier prompt and the answer (`answerPrompt`); each ask is
  still one stateless conversation.
- New tool `expect`: claims as data (members by id and/or kind, a field, a value, or a
  count). After the loop Keel measures them on the regenerated structure (`verify` in
  `agent/tools.py`) and returns `AgentReply.checks` with ✓/✗ and what it measured. The
  system prompt tells the model to state every concrete claim this way.
- Destructive steps need no separate confirm: every answer is a preview to keep or undo
  (ADR 035).

## Consequences

- A wrong claim is visible at once (e.g. "3 frames" when 2 were changed).
- Checks cover member fields and counts; geometric checks (clearances, weights) can be added
  as fields later.
