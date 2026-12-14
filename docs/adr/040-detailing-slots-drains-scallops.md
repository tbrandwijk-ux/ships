# ADR 040: Detailing: slots, drain holes and weld scallops

Status: accepted (2026-12-14)

## Context

Iteration 17 of the plan: after the main structure, the detail engineering features every
yard models (ShipConstructor, Cadmatic and AVEVA all have slot/cutout catalogues and
drain/scallop standards). Detailing was frozen until the interaction stories ran smoothly
(2026-12-12); Thomas asked to build the rest in one go (2026-12-14).

## Decision

A detailing pass (`structure/detail.py`) after trimming decides positions from the plans;
the geometry (`_details` in `structure/geometry.py`) cuts them out of the section face of
the transverse member before extrusion, like snipes (ADR 026).

- Slots: where a longitudinal with a profile crosses a frame, web frame or floor (same
  body, inside the longitudinal's x range), the transverse member gets a slot along the
  longitudinal's plane, from the shell: the section's boundary band up to the profile
  height + 20 mm, as wide as the profile's widest part (web or flange/bulb) + 2 x 2 mm.
- Drain holes: semicircles at the bottom shell in plate floors, radius 50 mm, one in each
  bay between girders and bottom longitudinals; without bottom longitudinals every 600 mm,
  not within 150 mm of a girder.
- Weld scallops: semicircles radius 35 mm at the shell in plate floors where a girder
  meets the shell.
- Generator parameters, editable in the Hoofdconstructie card: `slots` (on/off),
  `drain_hole_radius_mm` and `scallop_radius_mm` (0 = none).

ASSUMPTIONS, to confirm with Thomas: open slots without collar plates; the clearances and
radii above; drain hole spacing. Watertight bulkheads get no slots (the longitudinal stays
continuous through them for now; watertight collars come with plate splitting).

## Consequences

- Member solids and weights include the cut-outs; `MEMBER_CACHE_VERSION` is bumped, so the
  first generation after this change rebuilds every member.
- Per-member overrides of slot type and collar plates are a next step; the positions are
  plain plan data, so an override per member fits the existing edit model (ADR 023).
