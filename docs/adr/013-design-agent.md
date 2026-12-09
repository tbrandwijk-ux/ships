# ADR 013: Design agent on the operation DSL, Claude in an EU region

- Status: accepted for iteration 5. Not yet run against a real model: no credentials are
  configured (see "Setup").
- Date: 2026-12-09

## Context

Iteration 5 adds the AI part of Keel (VISION): the user types an instruction in plain
language ("maak de bodemlangsspanten HP 140x7", "zet de spantafstand midscheeps op 600"),
the model edits the structure, explains what it did and what the rule check says, and the
user can correct it. Requirements from the brief and Thomas:

- The AI must not have powers the user lacks, and its edits must be traceable and undoable.
- AI proposals and human corrections are logged, as training data for later (iteration 6).
- Hosting in the EU.

## Decision

**Tools on the existing DSL.** The agent has four tools (`keel_geometry/agent/tools.py`):

| Tool               | What                                                                                                  |
| ------------------ | ----------------------------------------------------------------------------------------------------- |
| `get_vessel_state` | Hull size, grid, generator and rule parameters, member and rule-status counts, catalogue, last 10 ops |
| `list_members`     | Members with scantlings and worst rule status, filtered by kind, frame range or status                |
| `get_rule_report`  | ISO 12215-5 basis, issues and checks (problems first)                                                 |
| `apply_operations` | A list of `VesselOperation`s; input schema generated from the Pydantic DSL                            |

`apply_operations` goes through `service.apply_operation`, the same path as the UI, with
`author = ai` and the user's prompt on every logged operation. Its result is the regenerated
structure and rule-status counts, so the model sees the effect of its own change (rule
feedback inside the loop). Invalid operations come back as error tool results and the model
can correct itself; the agent also refuses member ids that don't exist (the log itself
accepts them, because members can disappear after a regeneration).

**Training data.** The operation log already holds everything needed: AI operations with
their prompt, and the human operations (or undos) that follow them. No separate store.

**Manual loop over the Messages API** (`agent/loop.py`), not a hosted agent: the tools run
inside the geometry service against its own store, and the same code runs on Amazon
Bedrock and the Claude API. At most 12 model turns per prompt. The system prompt and tools
are static and the request sets top-level `cache_control`, so turns after the first hit the
prompt cache.

**Model.** Claude Opus 5.5 with adaptive thinking (always on for this model) and effort
`medium` (env `KEEL_LLM_EFFORT`). No forced `tool_choice` (Opus 5.5 rejects it); the
prompt asks the model to read the state first.

**Hosting** (`agent/llm.py`), by environment variable only, no secrets in the repo:

| Variable            | Default                          | Meaning                                                        |
| ------------------- | -------------------------------- | -------------------------------------------------------------- |
| `KEEL_LLM_PROVIDER` | `bedrock` if AWS creds are found | `bedrock`, `anthropic`, or a fallback list `bedrock,anthropic` |
| `KEEL_LLM_REGION`   | `eu-central-1` (Frankfurt)       | AWS region of Claude in Amazon Bedrock                         |
| `KEEL_LLM_MODEL`    | `anthropic.claude-opus-5-5`      | Model id override (first provider only)                        |
| `KEEL_LLM_EFFORT`   | `medium`                         | `low` / `medium` / `high`                                      |

Bedrock uses `AnthropicBedrockMantle` (the Messages API on `bedrock-mantle.{region}`), with
`AWS_BEARER_TOKEN_BEDROCK` or the AWS credential chain. The Claude API (`ANTHROPIC_API_KEY`)
offers no EU data residency (`inference_geo` is global or US), so it is for development, or
an explicit fallback after Bedrock. Failover happens only on the first turn of a prompt and
only for unreachable, overloaded or rate-limited providers.

**Refusals.** A `refusal` stop reason ends the prompt without changes and tells the user.
Server-side refusal fallbacks are not available on Bedrock; not needed for this domain.

**UI.** One prompt bar above the bottom buttons, and the last answer as a card with the
tool steps folded away. No chat history yet: each prompt is independent, and the recent
operations in `get_vessel_state` give the model the context of earlier edits. Without a
configured model, the bar is disabled and `POST /api/shells/{id}/agent` answers 503.

## Consequences

- One prompt can write several log entries; undo takes them back one at a time.
  ASSUMPTION: acceptable for now; grouping operations per prompt is a later change.
- Requests take as long as the model plus regeneration (a few seconds to about 20 s on the
  superyacht); the request is synchronous.
- Tests use a scripted fake client (`tests/test_agent.py`); the real model is untested
  until credentials are set.

## Setup (demo on Fly.io)

1. AWS account with access to Claude Opus 5.5 in Amazon Bedrock, region `eu-central-1`.
2. `fly secrets set AWS_BEARER_TOKEN_BEDROCK=…` (or `AWS_ACCESS_KEY_ID` and
   `AWS_SECRET_ACCESS_KEY` of an IAM user with `bedrock-mantle:CreateInference`).
3. To verify: check in the AWS console that requests stay in the EU (regional endpoint or
   EU inference profile, not global routing). TO VERIFY at setup.
