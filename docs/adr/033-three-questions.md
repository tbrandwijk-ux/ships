# ADR 033: Three questions instead of the set-up wizard

Status: accepted (2026-12-14)

## Context

The set-up wizard of ADR 021 had tabs (hull, superstructure, connections) and asked
everything before the first structure appeared. Story 1 of the user-story plan (iteration 14) asks for a calmer start: a few questions, then a full structure that the user tunes in
the model itself.

## Decision

- One page with three questions: vessel type (yacht / workboat / inland), framing system
  and frame spacing. "Constructie maken" applies them and generates.
- Everything else (material, web frame interval, profiles, connections, superstructure
  material) sits under a folded "Meer instellingen" and keeps the defaults of ADR 006/021.
- The vessel type is a preset over existing generator parameters, not a new schema field
  (`withVesselType` in `apps/web/src/wizard.ts`). The current type is guessed back from the
  parameters (`vesselTypeOf`), so no schema change and no migration.

ASSUMPTION: presets per type. Yacht: steel hull with aluminium superstructure, web frame
every 4 frames. Workboat: all steel, every 4. Inland vessel: all steel, every 3 (heavier
cargo decks). Sources are general practice (superyachts commonly have aluminium
superstructures; web frame intervals of 3-5 frames are usual in Cadmatic/AVEVA templates);
to be confirmed by Thomas.

## Consequences

- First structure in one click after import; detail moves to selection-based edits
  (ADR 027, 030-032).
- Adding a new vessel type is one case in `withVesselType`.
