# ADR 037: Tools that follow the selection

Status: accepted (2026-12-14)

## Context

CutWise CAD AI shows a short tool rail that changes with what is selected (a face offers
Push/Pull, Sketch, Hole). In Keel the member actions sat in the right-click menu and the
selection bar, and the add tools behind the Plaatsen menu. Thomas asked to adopt the rail.

## Decision

- Below the two panel buttons of the left rail (ADR 027) a short list of tools, each an
  icon with a one-word label:
  - nothing selected: Schot, Platform, Langs (click-to-add, ADR 034) and Snede;
  - a member selected: Gelijke (all of the kind, ADR 030), Ring (frame ring, ADR 031),
    Kopieer (to a frame range, ADR 032, only once the member has its own changes), Snede
    (section through this member), Isoleer (show only this kind) and Wis.
- No tools while placing or picking a range: those have their own bar.
- The tools only call existing actions; the right-click menu keeps the full list.

## Consequences

- The most used actions are one click away and visible without knowing the context menu.
- The rail stays narrow (52 px); labels are one word.
