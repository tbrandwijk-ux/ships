# ADR 029: Demo structure prebuilt in the image

Status: proposed (parked 2026-12-14: Thomas tests locally until hosting is decided)

## Context

Fly logs (2026-12-14) showed why the online demo never showed a structure: the Fly account is
a trial, which stops a machine after 5 minutes, and a new `shared-cpu-1x` machine gets 5 s of
full CPU and then 6.25 %. A full superyacht generation (106 s of CPU) cannot finish in that
window, and health checks fail while it runs, so Fly answers 502/503.

## Decision

- The demo shell gets a stable id derived from the hull file (`demo` + sha256 prefix), so it
  is the same shell across restarts, deploys and the image build.
- `python -m keel_geometry.demo SEED HULL` imports the demo and generates its structure while
  the image is built, on the builder's CPU, into `/srv/demo/seed`.
- On start (`KEEL_DEMO_SEED`), files missing from `/data` are copied from the seed (member
  geometry above all). The prebuilt structure replaces the stored one only when it fits the
  demo's current history and the stored one does not, so a user's edits are kept.

## Consequences

- The demo opens at once after a deploy; edits rebuild only the members they change.
- The first deploy switches the demo to the new stable id: earlier edits on the old demo shell
  stay on the volume but are no longer shown.
- The image build takes about a minute longer. Uploads of new hulls still need real CPU: a
  paid account with a `performance` machine is still needed for hosting.
