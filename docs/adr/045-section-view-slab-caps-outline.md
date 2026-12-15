# ADR 045: Section view with a thin slab, caps and cut outlines

Status: accepted (2026-12-15)

## Context

Thomas (2026-12-15) found the section view hard to read:

- The clip slab is too deep. It was 0.9 frame spacing behind the frame, so a frame showed
  in front of the next one.
- Cut faces have no cap.
- Real edges are missing.

The caps were a back-face mesh behind the member. But the glTF members are double sided,
so the member's own back faces drew in front of the cap, and the cut looked hollow.

## Decision

- The slab is ±75 mm around the viewed frame (`section.ts`, `sectionSlab`). That shows the
  frame plus a short stub of every longitudinal, girder and plate it meets.
- In section view, member materials draw front faces only. The cap mesh then fills every
  cut, in the member colour pulled 45% towards a dark grey, so cuts read as cuts and
  members stay recognisable.
- The client computes the outline where the front clip plane cuts the members
  (`sectionOutline`: a triangle-plane intersection, skipping meshes whose box lies on one
  side). It is drawn as dark lines on the plane, so the result reads like a drawing.

## Consequences

- No server change. The outline is recomputed when the section frame or the structure
  changes. For about 500 members that takes a few milliseconds after the box test.
- Normal (non-section) view is unchanged.
