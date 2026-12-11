# ADR 025: Copy member edits and templates

Status: accepted (2026-12-11)

## Context

Thomas (ADR 021): a detail made on one member (one frame, one bracket, one stiffener) must be
copied to other frames, or saved as a template ("frame template") to reuse. This must work for
every member type.

## Decision

- Three new operations in the log, each a single undo step:
  - `copy_member_edits {member_id, targets}`
  - `save_template {name, member_id, member_kind}`
  - `apply_template {name, targets}`
- A copy or a template carries the member's hand changes without its place (`frame`,
  `offset_mm`, `position_mm`). Profile, thickness, height, arm, connections, holes and radius
  are copied. Fields that do not apply to a target are ignored by the generator.
- Copying merges into each target's own overrides, the same as editing it by hand. "Terug naar
  gegenereerd" still works per target.
- Templates live in the operation log, so they follow undo and rollback. They are returned in
  `Structure.templates`. They belong to one vessel for now; a template library shared between
  projects comes later.
- UI (member card): "Kopieer naar Fr a t/m b" picks members of the same family. Family is the
  id without its frame number, so a bottom bracket only goes to bottom brackets. There is also
  "Opslaan als template", and a template list per member kind with "Toepassen".

## Next

- Apply a template to a frame range in one step.
- Templates shared between vessels.
