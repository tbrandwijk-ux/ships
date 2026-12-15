# Keel: handover for a new contributor

A short guide for joining Keel with your own Claude Code. Read it once, then read
[docs/VISION.md](docs/VISION.md) (product brief, in Dutch) and skim [docs/adr](docs/adr).
`CLAUDE.md` holds the same rules for your AI engineer; Claude Code reads it automatically.

## What Keel is

Keel is an AI-native, cloud-based 3D modeller for ship structure. The hull and deck shell
(the skin model, including the superstructure) goes in. The internal structure comes out:
frames, web frames, longitudinals, girders, bulkheads, decks, floors, brackets, then the
detailing (slots, collars, scallops, drain holes) and the production split (plate seams,
blocks). Think Cadmatic or ShipConstructor in function, Onshape in feel: lean, minimal UI,
with depth when you need it. Every vessel type that floats, yachts and commercial.

Two ways of working, on one model:

- **Generate.** A few questions and about ten parameters produce a complete structure of
  real solids.
- **Edit by hand.** Change one member or all of a kind, place plates and stiffeners, sketch
  cut-outs on a plane, copy edits to a frame range, save templates. Hand edits survive
  regeneration because every change is an operation in a log (ADR 009).

An assistant (Claude) makes the same edits from plain language, on the current selection,
with a preview to keep or undo (ADR 013, 035, 036).

Scope decisions by Thomas, the product owner:

- The skin model is always the outside of the plating; thickness goes inward.
- No hull design or fairing, no rule or class checks (ISO 12215 was removed, ADR 012 is
  superseded).
- Production means plate splitting and block division in 3D only. No DXF, no unfolding,
  no nesting.
- Keel stays 3D native: no separate 2D plane view.
- The whole UI is in English.

## Where it stands (December 2026)

The last big change is the **workbench redesign** ([PR 37](https://github.com/tbrandwijk-ux/ships/pull/37),
[ADR 042](docs/adr/042-workbenches-redesign.md)):

- Five workbenches in the top bar: **Shell, Setup, Structure, Detail, Production**, each
  with a status dot.
- A floating tool rail per workbench with shortcuts (V select, B/L bulkheads, P deck,
  F frame, N longitudinal, K sketch on plane, G move, C copy to range, M mirror, S section).
- One inspector on the right that follows the workbench and the selection.
- A frame ruler at the bottom; clicking a frame shows its section. A context bar above it
  acts on the selection.
- Detail marks drawn as dots per kind; a readiness checklist with one-click fixes and a
  "Mark production ready" operation.
- Light and dark theme.

Before that: live structure with incremental meshes (ADR 016), deckhouse structure
(ADR 017), frame connections and brackets (ADR 022), deep per-member edits (ADR 023 to 026),
multi-select, live dimensions, range copy, click-to-add (ADR 030 to 039), detailing and
production (ADR 040, 041).

Latest: the **aluminium longitudinal style** ([ADR 044](docs/adr/044-aluminium-longitudinal-style.md)):
Setup → "Aluminium yacht" gives web rings every 1200 mm, a double bottom with tank top,
watertight floors, girders with keel brackets, deck girders, pillars and the reference
detailing (R35, flanged lightening holes, manholes, slot welds). It is calibrated on a
reference construction from Thomas that **must stay private**: never commit it or anything
made from it; `scripts/compare_reference.py` reads it from a local path. The section view
now uses a thin slab with caps and cut outlines ([ADR 045](docs/adr/045-section-view-slab-caps-outline.md)).

Thomas currently **tests locally on his Mac**. The online demo on Fly.io is paused: the
account is a trial and too small for full generation (see ADR 028 and draft PR 33).

## Run it locally

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 22 and pnpm 10.

```sh
git clone https://github.com/tbrandwijk-ux/ships.git keel && cd keel
uv sync --all-packages
pnpm install
uv run uvicorn keel_geometry.app:app --reload --port 8000   # terminal 1: geometry API
pnpm dev                                                      # terminal 2: http://localhost:5173
```

Or with Docker: `docker compose up --build`, then open <http://localhost:8080>.

Upload `testdata/hulls/superyacht.step` (the 50 m test superyacht, ADR 011). The first full
generation takes about 45 s on 4 cores; after that, edits rebuild only the changed members.
Data is stored on disk in `.data/` (`KEEL_DATA_DIR`); Postgres in `docker-compose.yml` is
not used yet.

The assistant needs Claude credentials. Without them its prompt is disabled, and everything
else works. Set them through environment variables, never in the repo:

| Variable            | Meaning                                                    |
| ------------------- | ---------------------------------------------------------- |
| `KEEL_LLM_PROVIDER` | `bedrock`, `anthropic`, or a fallback list                 |
| `KEEL_LLM_REGION`   | AWS region for Bedrock, default `eu-central-1` (Frankfurt) |
| `KEEL_LLM_MODEL`    | model id override                                          |
| `KEEL_LLM_EFFORT`   | `low`, `medium` or `high`                                  |

Standard AWS or Anthropic credentials are read from your environment as usual. Ask Thomas
which account to use; EU hosting is preferred.

## Architecture

| Path                | What                                                                         |
| ------------------- | ---------------------------------------------------------------------------- |
| `apps/web`          | React + Vite + react-three-fiber viewer and editor (`components/Studio.tsx`) |
| `services/geometry` | FastAPI + OpenCascade 8.0.1 via build123d/OCP: import, grid, generator       |
| `…/structure/`      | generator, connections, edits, detailing, production, GLB export             |
| `…/agent/`          | assistant tool loop on the operation language                                |
| `packages/schema`   | shared data model: Pydantic → JSON Schema → TypeScript                       |
| `testdata/hulls`    | regression hulls (`uv run keel-testhulls` regenerates them)                  |

Key ideas, each with its ADR:

- **Monorepo** with uv and pnpm workspaces (001).
- **OCCT on the server**, the browser only shows meshes (002).
- **Pydantic is the source of truth** for the schema (003). Edit
  `packages/schema/src/keel_schema/models.py`, then run
  `pnpm --filter @keel/schema generate`. Never edit `ts/generated.ts` by hand; CI checks it.
- **Units and axes** (004): millimetres; x forward, y to port, z up. Frame 0 is at the
  model's own zero point (usually the AP).
- **Operation log** as the source of truth, with undo/redo and member overrides (009).
  The structure is regenerated from shell + parameters + log.
- **Members are real solids** with thickness, not surfaces (010). The thickness side follows
  fixed rules, with transverse members towards the turning frame.
- **Live structure** (016): only changed members are rebuilt and sent (`mesh_key`). When you
  change member geometry, bump `MEMBER_CACHE_VERSION` (now 9).
- **Background generation** with progress polling (028).

The ADR index is the folder [docs/adr](docs/adr); numbers are in order of decision. ADR 012
is superseded, ADR 029 lives only in draft PR 33.

## Working agreements

- **Language.** Talk to Thomas in Dutch. Code, comments, ADRs and the UI are in English.
- **An ADR for every architecture choice**, in `docs/adr/NNN-title.md`, with status and the
  reason. Mark shipbuilding assumptions with `ASSUMPTION` in code and ADR.
- **Shipbuilding defaults** (sizes, spacings, bracket rules): research them, look at how
  ShipConstructor, Cadmatic, AVEVA or NX do it, set an editable default, cite the source in
  the ADR and keep going. Ask Thomas only for real product choices.
- **Plan first for big structural changes**: propose a short plan and wait for Thomas's OK.
- **Keep the UI minimal**: no new panel unless an iteration goal asks for it.
- **Run the checks before every push**, `pnpm format:check` above all (Prettier also checks
  Markdown, and it has broken CI before):

  ```sh
  uv run ruff check . && uv run ruff format --check . && uv run mypy packages/schema/src services/geometry/src && uv run pytest
  pnpm format:check && pnpm lint && pnpm typecheck && pnpm test
  ```

  The full pytest run takes several minutes.

- **Branches and PRs**: work on a branch, open a PR against `main`, squash-merge once CI is
  green. The repository has no auto-merge. A push to `main` would deploy the demo if the Fly
  token is set; it is paused for now.
- **No secrets in the repo.** Credentials go in environment variables or GitHub secrets.

## Open points

- **Open PRs**: [PR 38](https://github.com/tbrandwijk-ux/ships/pull/38) fixes "Isolate hangs
  the page" (ready to merge on green CI); draft [PR 33](https://github.com/tbrandwijk-ux/ships/pull/33)
  prebuilds the demo structure for when hosting resumes.
- **Thomas's test round** of the redesign on his Mac: feedback still to come.
- **Shipbuilding assumptions** waiting for Thomas: thickness side per member type,
  generator defaults (web frame every 4 frames, HP profiles, 6 mm shell), longitudinals on
  planes or by girth, collar lap 40 mm, vessel-type presets, hole and snipe sizes. Search
  the code for `ASSUMPTION`.
- **Assistant**: needs an EU Claude account (AWS Bedrock Frankfurt or Anthropic API).
- **Hosting**: no paid hosting while testing. A bigger always-on machine (or a faster
  generator) is needed before the online demo is useful again.
- **Speed**: full generation of the superyacht is about 45 s on 4 cores; worth profiling.
- **Dataset**: AI-driven generation (iteration 6) waits for Thomas's structure dataset.
- **Aluminium style follow-ups** (ADR 044): longitudinals normal to the shell along the
  girth, margin plate, tripping plates, oval holes in deck webs, end brackets at bulkheads.
- **Flaky test**: `test_midship_geometry_matches_hand_values` failed once and passed on
  rerun; not yet investigated.
- **Restyle**: the older inspector cards (GridCard, StructureCard, MemberCard, PlaceTool)
  are embedded unchanged and could get a full restyle.
- **Postgres**: projects and the log still live on disk; moving to Postgres is planned.
