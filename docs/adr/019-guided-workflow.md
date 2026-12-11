# ADR 019: Guided workflow and a calmer screen

Status: proposed (shown to Thomas before merging)

## Context

After ADR 018 Thomas (2026-12-11) wants Keel to stay 3D native, but found the UI still
unclear ("niet duidelijk wat de gebruiker moet doen") and cluttered.

## Decision

- **Workflow steps** over the model, top centre: Romp laden, Raster controleren, Constructie
  controleren, Aanpassen en aanvullen. The first step not done is highlighted; clicking a step
  opens its dialog. Raster and Constructie count as done once confirmed with ✓ in their
  dialog; this is remembered per hull in the browser (localStorage), not in the operation log,
  because it is guidance, not model data. The steps hide while a dialog or tool is open.
- **Status line** at the bottom of the model: one sentence saying what the user can do now
  (most specific context first: place tool, selected member, open dialog, next step), plus
  the mouse controls.
- **Labelled toolbar** in three named groups: Automatisch (Raster, Constructie), Zelf
  toevoegen (Plaat, Verstijver), Bekijken (Doorsnede, Passend). Only undo/redo and open stay
  icon-only. The separate grid-lines toggle is gone: lines show while the Raster dialog is open
  (and via its own checkbox).
- **Less at once**: the parts list is folded by default; no floor grid; no duplicate titles in
  dialogs; the assistant bar only shows when a model is configured.
- Feature names use the member's base name ("Webspant Fr 30") with the change as detail
  ("verplaatst +250 mm").
