# ADR 003: Pydantic is the source of truth for the shared schema

- Status: accepted
- Date: 2026-12-09

## Context

The data model (VISION section 4) is used by the geometry service, the future rule engine
and AI agent (all Python), and by the web client (TypeScript). The agent's tool DSL will be
JSON Schema, which Pydantic produces natively.

## Decision

- Models live in `packages/schema/src/keel_schema/models.py` (Pydantic v2).
- `pnpm --filter @keel/schema generate` exports JSON Schema (`packages/schema/schema.json`)
  and generates `packages/schema/ts/generated.ts` with json-schema-to-typescript.
- Both generated files are committed. CI regenerates them and fails on a diff.
- Fields with defaults are required in the serialization schema, so TS types match what
  the API actually returns.

## Consequences

- Editing the model is a Python change plus one generate command.
- The same JSON Schema can feed the LLM tool definitions in iteration 5.
