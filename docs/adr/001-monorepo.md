# ADR 001: Monorepo with uv and pnpm workspaces

- Status: accepted
- Date: 2026-12-09

## Context

Keel has a TypeScript web client and several Python services that share one data model.
Changes to the model must land in client and services together.

## Decision

One repository with:

- `apps/web`: TypeScript, Vite, React, react-three-fiber.
- `services/geometry`: Python geometry service. `services/rules` and `services/agent` start
  as placeholders and become packages in iterations 4 and 5. (They became modules of the
  geometry service instead, `rules/` and `agent/`: ADRs 012 and 013.)
- `packages/schema`: shared data model (ADR 003).
- `testdata/hulls`: regression hulls.

Python uses a **uv workspace** (root `pyproject.toml`, one `uv.lock`), JS uses a **pnpm
workspace**. Lint: ruff + mypy (strict) for Python, eslint + prettier for TS. Tests: pytest
and vitest. One container per service, Docker Compose for the local stack.

## Consequences

- `uv sync --all-packages` and `pnpm install` set up everything.
- CI runs every check on every PR, no per-package pipelines needed yet.
