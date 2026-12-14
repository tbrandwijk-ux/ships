# ADR 039: Always-visible model status

Status: accepted (2026-12-14)

## Context

CutWise CAD AI keeps a verdict on the part in view at all times ("Manufacturable · Make").
Thomas asked for the same in Keel: a fixed line such as "Constructie OK · 3 conflicten ·
12,4 t".

## Decision

- A pill at the left of the status line (`components/StatusPill.tsx`, `status.ts`):
  "Constructie OK · n meldingen · n onderdelen · weight". A click shows the messages and
  the weight per member kind.
- Messages: warnings and errors of the structure (`Structure.issues`) plus members without
  a solid volume (the display-only fallback of thickening). Errors turn the dot red and
  the text into "Constructie heeft fouten"; warnings turn it orange.
- Weight: sum of member solid volumes times density. ASSUMPTION: steel 7850 kg/m³,
  aluminium 2700 kg/m³; no welds, paint or outfitting. Computed in the client from data it
  already has; no new API.

## Consequences

- The user always sees whether the model is sound and what it weighs, and sees the effect
  of an edit on weight at once.
- Clash checks between members are not computed yet; when they are, they join the
  messages here.
