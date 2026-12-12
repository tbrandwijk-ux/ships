# ADR 027: Selection context bar and a calmer screen

Status: accepted (iteration 10, approved by Thomas 2026-12-12)

## Context

Thomas found Keel unclear and cluttered and pointed at Ploterr as an intuitive way of
working: you work in the model itself, not in lists and number dialogs. We re-planned around
user stories (iterations 10 to 15). Story 2: "I click a frame, web frame, stiffener or plate and
change its main sizes in a small bar next to it; every change takes at most three clicks and
shows within a second, without an OK button."

## Decision

- **Context bar next to the selection.** Clicking a member shows a small bar beside it in the
  model (drei `Html` at the member's centre), with at most three key fields per kind
  (`selection.ts` `keyFields`: profile first, else thickness; then height, corner radius for web
  frames, holes for floors, arm for brackets, frame or position). Changes apply at once as
  operations; Ctrl+Z undoes. "Meer" opens the existing full card (ADR 018 dialog with OK and
  Annuleren) for every detail, copies and templates. Escape clears the selection.
- **Hover** tints the member a click would select and shows a pointer cursor.
- **Toolbar** shrinks to open, undo, redo, fit, then three labelled buttons: Genereer (menu:
  Opzet, Raster, Hoofdconstructie, Opbouw), Plaatsen (menu: Plaat, Verstijver) and Doorsnede.
- **Side panel folds to a rail** with two buttons, Geschiedenis (the feature list, ADR 018) and
  Onderdelen. The panel opens on demand and folds back with ×.
- **Feature list merges** consecutive edits of the same member into one row ("2 wijzigingen,
  laatste R 800"); rows never merge across the rollback bar, so rolling back stays exact.
- **Next step only**: the six-step route bar (ADR 019/020) becomes one button "Stap n van m,
  Volgende: …", hidden once all built steps are done. The route stays in `guide.ts`.

## Consequences

- The model gets most of the screen; deep editing is still one click away ("Meer").
- Multi-select (Shift, box) and double-click to select a whole frame ring are not in this
  iteration; they come with handles and snapping (iteration 11) where they are needed.
- The bar follows the member when the view turns; near the screen edge it can fall partly
  outside the view. Acceptable for now.
