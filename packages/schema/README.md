# @keel/schema / keel-schema

Shared data model. **Python (Pydantic) is the source of truth** (ADR 003).

- Edit `src/keel_schema/models.py`.
- Regenerate TypeScript: `pnpm --filter @keel/schema generate` (writes `schema.json` and `ts/generated.ts`).
- CI fails when the generated files are out of date.
