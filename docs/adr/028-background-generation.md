# ADR 028: Structure generation in the background, with progress

Status: accepted (bug fix "Failed to fetch", 2026-12-14)

## Context

Thomas got "Failed to fetch" on the online demo and the structure took very long to load.
Measured on the 50 m superyacht demo (441 members): a full generation takes 45 s on 4 cores
and 106 s on one core. The demo runs on a Fly.io `shared-cpu-1x` machine (one shared core,
so `workers()` is 1 and every member is built in series, slower still when the CPU is
throttled). `GET /structure` held the request open for the whole generation. Fly's proxy
closes a request that has sent no bytes for 60 s, which the browser reports as
"Failed to fetch". A full generation happens after every deploy that bumps
`GENERATOR_VERSION`, on a new upload, and after edits that touch many members (spacing,
generator parameters). Rapid edits also started overlapping generations on the one core.

## Decision

- `GET /api/shells/{id}/structure` waits at most 20 s. If the structure is not ready it answers
  **202** with `StructureProgress` (`done`, `total` members). Generation continues in a
  background thread; the next request for the same state joins it.
- **One generation at a time** (`service._generate_lock`); a request that waited re-checks
  the stored structure first, so the same state is never built twice.
- `build_all` **stores each member as soon as it is built** and reports progress. In the
  process pool it uses a few batches per worker. A machine that stops halfway (Fly auto-stop)
  resumes from the members on disk.
- The web client polls every second while it gets 202, shows "Constructie wordt gegenereerd:
  n van m onderdelen…" in the status line, and retries up to three network failures (e.g. the
  demo machine is starting) before showing an error.
- **Warm-up**: with `KEEL_WARMUP=1` (set in the demo image) the service imports the demo hull
  and generates its structure in the background on start, so the first visitor after a deploy
  usually finds it ready.

## Consequences

- No request runs longer than about 20 s, so the 60 s proxy limit no longer breaks loading.
- Waiting is still as long as the CPU needs. Real speed needs more cores (the pool already
  uses up to 4 workers) or a faster generator; a bigger demo machine is Thomas's call (cost).
- Other callers of `structure()` (agent, meshes endpoint) still block, but share the lock.
