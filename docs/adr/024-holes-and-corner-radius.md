# ADR 024: Lightening holes and web-frame corner radius (deep edits, part 2)

Status: accepted (2026-12-11)

## Context

Thomas (ADR 021): one web frame must get its own corner radius, holes and cutouts, and the
same per-member depth must hold for every member type.

## Decision

- New override fields on `MemberOverride` (and shown on `Member`):
  - `hole_diameter_mm` and `hole_spacing_mm` for floors and web frames. 0 removes the holes.
  - `corner_radius_mm` for web frames: the inner (free) edge of the ring gets corners of at
    least this radius. Built as a morphological opening of the inner offset: shrink by depth
    plus radius, grow back by radius with arcs (`_Offsets.rounded`). 0 is sharp.
- Hole placement (`geometry._hole_centres`):
  - Floors: on a line halfway between the shell and the floor top, at ±(k + ½)·spacing from
    the centre line, so the keel girder stays clear.
  - Web frames: evenly spread along the middle of the band.
  - A hole is cut only where it lies wholly inside the web; otherwise it is left out.
- Defaults: no holes and sharp corners until the user sets them. The default spacing is 2.5×
  the diameter. ASSUMPTION: common practice keeps a lightening hole to at most half the web
  depth, with at least a quarter of the depth of material on either side. Keel does not
  enforce this (rule checks are out of scope, ADR 012 superseded). The member card simply
  shows the depth.
- Cache: `MEMBER_CACHE_VERSION` 4, `GENERATOR_VERSION` 8.

## Next

- Snipes per stiffener end.
- Holes and radius as parametric defaults per range.
- Copying an edit to other members, and templates (ADR 021).
