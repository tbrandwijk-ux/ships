# Keel

AI-native cloud modeller for ship structure: the hull shell goes in, the internal
structure comes out. See [docs/VISION.md](docs/VISION.md) and [docs/adr](docs/adr).

**Status: iteration 5 + phase A of the modeller (ADR 014).** Layout like Onshape (toolbar, feature list, property panel), section view with real plate thickness, drag members along their plane, keerspant-based thickness sides. Upload a closed STEP or IGES shell, set the grid, generate the main structure from about 10 parameters, then change members by hand (thickness, profile, move, delete, add). Every change is an operation with undo/redo, and hand changes survive regeneration. Members are real solids (plates with thickness, profiles with web and bulb or flange, ADR 010). A rule check after ISO 12215-5 colours members by result and shows the working per member (ADR 012; formulas still to be verified against the standard). A prompt bar lets Claude make the same edits from plain language, logged as AI operations (ADR 013; needs `KEEL_LLM_*` / AWS Bedrock credentials, EU region).

## Run it

With Docker:

```sh
docker compose up --build
# open http://localhost:8080 and upload testdata/hulls/superyacht.step
```

Without Docker (Python 3.12 + uv, Node 22 + pnpm):

```sh
uv sync --all-packages
pnpm install
uv run uvicorn keel_geometry.app:app --reload --port 8000   # terminal 1
pnpm dev                                                      # terminal 2, http://localhost:5173
```

## Online demo

Every push to `main` deploys to Fly.io (Amsterdam) via `.github/workflows/deploy-demo.yml`,
as one container (`deploy/demo.Dockerfile`). One-time setup, see
[ADR 005](docs/adr/005-online-demo.md):

1. Create a Fly.io account and an access token (dashboard → Account → Access Tokens).
2. Add it to the GitHub repository as secret `FLY_API_TOKEN`
   (Settings → Secrets and variables → Actions).
3. Optional: add secret `KEEL_DEMO_PASSWORD` for a password prompt (any user name).
4. Run the "Deploy demo" workflow (Actions tab). The demo is at `https://keel-shipstructure.fly.dev`.

## Layout

| Path                | What                                                                                               |
| ------------------- | -------------------------------------------------------------------------------------------------- |
| `apps/web`          | React + react-three-fiber viewer                                                                   |
| `services/geometry` | FastAPI + OCCT 8.0.1 (build123d/OCP): import, generator, rules (`rules/`), design agent (`agent/`) |
| `packages/schema`   | shared data model, Pydantic → JSON Schema → TypeScript                                             |
| `testdata/hulls`    | regression hulls (`uv run keel-testhulls` regenerates them)                                        |

## Checks

```sh
uv run ruff check . && uv run ruff format --check . && uv run mypy packages/schema/src services/geometry/src
uv run pytest
pnpm lint && pnpm typecheck && pnpm test && pnpm format:check
```
