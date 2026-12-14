# ADR 034: Click-to-add

Status: accepted (2026-12-14)

## Context

Placing a member by hand (ADR 015, 021) meant choosing plate or stiffener, then a plane,
then typing a position and up to six bounds, or picking each bound with ⌖. Story 5 of the
user-story plan asks for the way Ploterr and Onshape work: pick what, point, click, done.

## Decision

- The Plaatsen menu lists what can be placed, each on its own plane: Dwarsschot,
  Langsschot, Platform / dek, Spant, Langsspant (y-vlak), Langsspant (z-vlak).
- While the tool is open a see-through blue plate follows the cursor
  (`components/PlaceGhost.tsx`), snapped like before (nearest frame on x, 10 mm on y and z),
  with a label: what, where, and up to which members it runs.
- A click places the member at once and selects it, so the selection bar (ADR 027) edits
  thickness or profile right away. Esc closes the tool. The popover keeps the exact fields
  for typed positions and hand-picked bounds; bounds set there win.
- Automatic bounds (`previewAt` in `place.ts`): on each axis other than its own, the member
  runs to the nearest planar plate on either side (bulkhead, deck plate, deckhouse wall)
  whose box reaches the click point within 100 mm, else to the hull. Bounds are stored as
  `bound_refs` (ADR 021), so they follow when that plate moves.
- Member boxes come from the viewer's meshes (`StructureModel.onBoxes`), so no new API.

## Consequences

- One click for the common case; exact entry stays available.
- Curved decks have no plane, so they do not bound yet; a platform under the main deck runs
  up to the hull/deck surface, which the geometry service already trims to.
- The ghost is a rectangle over the body's bounding box; the placed member is trimmed to
  the hull, so the ghost can look larger than the result at the ends of the ship.
