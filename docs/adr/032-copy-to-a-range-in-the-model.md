# ADR 032: Copy to a range of frames by clicking in the model

Status: accepted (iteration 13, 2026-12-14)

## Context

User story 4: "I change one frame and copy it to a range by picking the range in the model,
not by looking up frame numbers." ADR 025 copied edits through two number fields under "Meer".

## Decision

- The context bar gets "Kopieer naar…" when the member has changes of its own (not only a
  new place) and sits on a frame.
- The bar then asks to click the first frame in the model, then the last. Clicks and the cursor
  snap to the nearest frame (`snapToFrame`). While the cursor moves, the members that would get
  the copy are tinted orange and the bar shows "Fr 14 – Fr 44 · 6 webspanten".
- The second click applies one `copy_member_edits` operation (ADR 025) to those members:
  same kind and family (`copy.ts`). Escape or Annuleren stops.

We chose two clicks over a click-and-drag because a left drag already turns the view.
