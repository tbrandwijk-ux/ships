# ADR 038: Dimensions in the model, click to type

Status: accepted (2026-12-14)

## Context

CutWise CAD AI shows dimensions on the part itself; a click on a dimension lets you type
the new value in place. In Keel a member's position could only be changed by dragging the
arrow (ADR 031) or in the card. Thomas asked to adopt clickable dimensions.

## Decision

- For the selected planar member Keel draws one dimension from its reference
  (`positionDim` in `place.ts`, drawn by `components/DimLabel.tsx`):
  - transverse members: from frame 0 (x = 0) along the member's foot, "Fr 26 · 14.300 mm";
    typing a value sets the frame number;
  - longitudinal planes: from the centreline, "1.300 mm uit hart";
  - horizontal planes: from the baseline, "1.970 mm boven basis".
- A click on the label turns it into a field; Enter applies an `override_member` with
  `frame` or `position_mm` (the same edit as dragging), Esc or clicking away cancels.
- Member extents come from the viewer's meshes (ADR 034); no new API.

## Consequences

- Position is readable and editable where the member is.
- Scantlings (thickness, height, radius) stay in the selection bar; dimensions for those
  can follow the same pattern later.
