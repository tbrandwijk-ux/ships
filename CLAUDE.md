# Keel: notes for AI engineers

Read `docs/VISION.md` (product brief, in Dutch) and `docs/adr/` before larger changes.

- Talk to the client (Thomas) in Dutch. Code, comments and ADRs in English.
- Propose a short plan per iteration and wait for approval before big structural choices.
- Every architecture choice gets an ADR. Mark shipbuilding assumptions with `ASSUMPTION`
  in code and ADR; ask instead of guessing.
- Internal unit mm, axes x forward / y port / z up (ADR 004).
- Schema changes: edit `packages/schema/src/keel_schema/models.py`, then
  `pnpm --filter @keel/schema generate`. Never edit `ts/generated.ts` by hand.
- Keep the UI minimal: no new panel unless an iteration goal asks for it.
- Checks: `uv run ruff check . && uv run ruff format --check . && uv run mypy packages/schema/src services/geometry/src && uv run pytest`
  and `pnpm format:check && pnpm lint && pnpm typecheck && pnpm test` (format:check covers Markdown too).
