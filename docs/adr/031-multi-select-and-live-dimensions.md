# ADR 031: Several members at once, and live dimensions

Status: accepted (iteration 12, 2026-12-14)

## Context

User story 3 asks to change position, height or corner radius by dragging, with a live
dimension and snapping, without typing a number. Story 2 needed more than one member at once.

## Decision

- **Selecting more**: Shift+click adds or removes a member; a double click (or right click
  "Selecteer spantring") selects the whole frame ring on that frame: frame, web frame, floor,
  deck beam and brackets of the same body. The extra members are tinted orange.
- **One change for all selected**: new operation `override_members` (ids + changes), one step
  in the history. The context bar shows "Wrang Fr 41 + 4 andere" and applies to all of them.
- **Live dimension while moving**: dragging the move arrow shows a label at the member ("Fr 27",
  "Fr 27 +120 mm", "z 1350 mm"). The label and the drop use the same snapping
  (`snapToFrame`: onto a frame within 30 mm, else off it in 5 mm steps).
- **Drag a value**: every number label in the context bar is a drag handle (Figma-style
  scrubbing): drag left or right, the value changes live in the field in steps that suit it
  (0.5 mm thickness, 5 mm heights and radii, 10 mm positions, one frame per 20 px) and applies
  on release.

## Consequences

- Handles drawn on the geometry itself for height and corner radius are not built: they need
  the ring's inner edge in the browser, which the viewer does not have. Scrubbing the label
  gives the same "no typing" result; 3D handles can follow when the geometry service sends
  edge anchors.
- The geometry updates on release, not during the drag (a rebuild takes 0.2 to 2 s).
