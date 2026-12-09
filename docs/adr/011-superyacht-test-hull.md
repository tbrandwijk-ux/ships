# ADR 011: Parametric superyacht test hull as default demo model

- Status: accepted
- Date: 2026-12-09

## Context

The Wigley hull is a good analytic benchmark but does not look like a ship: no transom, no
sheer, no flare, no superstructure. Thomas asked for a somewhat more realistic test model,
a simple superyacht. It has to be licence-free, closed and valid, and the hull, decks and
superstructure must be distinguishable so the shell import and grid (ADR 006) can be tested
on it.

## Decision

`keel_geometry.testhulls.superyacht` generates the model in code (build123d/OCCT) and
`uv run keel-testhulls` writes `testdata/hulls/superyacht.step` (deterministic; a test fails
when the committed file is stale). It becomes the default demo model (`GET /api/demo`).

The STEP file is a compound of three named closed solids (STEP product names):
`hull` (both hull sides, transom and main deck), `deckhouse_main` (underside cut by the hull
so it follows the sheered deck) and `deckhouse_upper`. Import still sees one shell with
three solids; role detection stays geometric, but is now done per solid so the main deck
under a tall superstructure still counts as deck. A separate `superstructure` part kind is
left for when the generator needs it (schema change).

The demo pointer in the store is now keyed by the hash of the demo file, so a changed demo
hull is imported again after a deploy instead of showing the old shell.

## ASSUMPTIONS (naval architecture, rough proportions, not a designed yacht)

- Type: ~50 m round-bilge displacement motor yacht. LOA 50 m, B 9.4 m at deck (9.0 m at the
  bilge), design draft 2.8 m (reference only), depth to main deck 4.4 m aft rising to 5.8 m
  at the stem (sheer). Displacement at T = 2.8 m ~ 590 m3, block coefficient ~ 0.47 (on L = 50 m, B = 9.0 m).
- x = 0 at the transom (model zero point, frame 0 there). Real yachts usually put the AP
  forward of the transom.
- Vertical flat transom, underside ~0.45 m below the design waterline.
- Keel line rises quadratically aft of 0.40 L (run) and forward of 0.62 L to a forefoot
  2.3 m above base at x = 46.5 m; straight-ish raked stem to the deck at x = 50 m. No bulb,
  no skeg, no appendages, no chines.
- Sections: superellipse bottom/bilge (exponent 2.8 at the transom, 2.0 amidships, 1.3 at
  the stem) up to 3.0 m, then topsides to the sheer. Wall-sided amidships (0.2 m flare),
  strong flare forward where the deck is wider than the waterline.
- Main deck flat athwartships (no camber), ruled between the sheer lines.
- Deckhouses: main deck house 14-37 m, 7.8 m wide, top at 7.5 m; upper (bridge) deck house
  19-33 m, 6.6 m wide, 2.6 m high. Raked fronts (2.0-2.2 m), 0.25 m side inset, elliptic
  front in plan. Faceted (polygonal) plan, no windows, no bulwarks, no sundeck.
- The hull surfaces are B-spline fits through sampled points and may dip up to ~10 mm below
  the baseline.

## Consequences

- Demo and regression tests run on a model with a transom, sheer, flare and superstructure,
  which is closer to what the generator (iteration 2+) has to handle.
- The Wigley hull stays for checks against closed-form values.
