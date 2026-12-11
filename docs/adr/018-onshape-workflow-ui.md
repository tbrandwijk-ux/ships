# ADR 018: Onshape-style workflow in the web UI

Status: proposed (iteration 9, shown to Thomas before merging)

## Context

Thomas (2026-12-11): Keel "does not look like Cadmatic, NX, ShipConstructor or Express
Marine in function, nor like Onshape in UI/UX". The UI had a text toolbar, a tree of inputs
and member groups, and a right-hand property panel. The operation log (ADR 009) was the
source of truth but invisible.

## Decision

Adopt the Onshape part-studio layout and its working patterns:

- **Feature list = operation log.** The left panel lists Romp, Raster and Genereren as base
  features, then every operation in order (readable label, detail, AI marker). Clicking a
  feature opens its dialog (member operations select the member).
- **Rollback bar.** Draggable onto any feature; everything after it is greyed out and not
  applied. Backed by a new endpoint `POST /api/shells/{id}/rollback {seq}` that sets the
  history head in one step. `Operation.discarded` marks entries replaced by a later operation;
  they are hidden from the list and cannot be rolled forward to.
- **Parts list** under the features, grouped by member kind, with an eye per group and per
  member. Hiding and isolating are view state only (not operations).
- **Icon toolbar** grouped as history | raster, generate | plate, stiffener | section, fit,
  grid lines.
- **Floating feature dialog** top-left over the model replaces the right-hand panel. Edits
  still apply live (fast feedback); OK keeps them, Annuleren rolls back to the history head at
  the moment the dialog opened.
- **View cube** (top right) with ship-term faces: Voor, Achter, BB, SB, Boven, Onder.
- **Context menu** on right click without dragging (right drag keeps panning): Bewerken,
  Verbergen, Isoleren, alle van dit soort isoleren, Alles tonen, Verwijderen. Also on rows in
  the parts and feature lists (Terugrollen tot hier).

## Consequences

- No new panel: the right panel is removed; the dialog and menu float over the model.
- Rolling back regenerates the structure for that state; cached member geometry (ADR 016)
  keeps this fast for states seen before.
- Next (iteration 10): 2D plane view and sketch on a plane, as in ShipConstructor/Onshape.
