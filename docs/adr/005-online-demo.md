# ADR 005: Online demo on Fly.io (Amsterdam), one container

- Status: proposed
- Date: 2026-12-09

## Context

Reviewers should be able to try Keel from a link, without Docker. The client prefers one
host, in an EU region. The geometry service runs OCCT (native, ~hundreds of MB, imports can
take seconds and use a lot of memory), so serverless platforms such as Vercel don't fit it.

## Decision

- **One container** (`deploy/demo.Dockerfile`): the FastAPI geometry service also serves the
  built web client when `KEEL_WEB_DIR` is set (SPA fallback to `index.html`, `/api` first).
  No nginx, no second process. The local `docker compose` setup stays as it is.
- **Fly.io, region `ams`** (`fly.toml`, app `keel-shipstructure`; `keel-demo` was taken), `shared-cpu-1x` with 1 GB RAM, a 1 GB volume on
  `/data` for uploaded hulls. Machines stop when idle and start on the next request
  (a few seconds cold start), so cost stays low for a demo.
- **Deploy from GitHub Actions** (`.github/workflows/deploy-demo.yml`) on every push to main
  and by hand. It creates the app and volume on the first run. Skipped while the secret
  `FLY_API_TOKEN` is missing.
- **Optional password**: when `KEEL_DEMO_PASSWORD` is set (GitHub secret, copied to a Fly
  secret by the workflow), everything except `/api/health` asks for HTTP Basic auth. Any
  user name works. This is a demo gate, not user accounts.

## Alternatives

- Render (Frankfurt): similar, but the free tier has 512 MB RAM and sleeps, and persistent
  disks require a paid instance. Fine as a fallback; the same Dockerfile works there.
- Vercel for the web app plus an EU container for geometry: two hosts and CORS, rejected by
  the client in favour of one host.

## Consequences

- One instance, no horizontal scaling. Uploads are shared between all demo users (no
  projects or accounts until iteration 3).
- Memory: large STEP imports may need more than 1 GB; raise `memory` in `fly.toml`.
