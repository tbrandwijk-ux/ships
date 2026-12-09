# ADR 009: Operation log as source of truth, undo/redo, member overrides

- Status: accepted for iteration 3
- Date: 2026-12-09

## Decision

**The operation log is the source of truth.** The vessel state (grid, generator parameters,
hand edits) is rebuilt by replaying the active operations from the defaults derived from the
shell. Nothing else is stored as state. Human and AI write the same typed operations
(`VesselOperation`), so undo, history and the training log work the same for both
(VISION principle 3).

**Undo/redo by moving a head pointer.** `state.json` holds `head` (last active sequence
number) and the `discarded` set. Undo moves `head` back, and redo moves it forward. A new
operation after an undo marks the undone ones as discarded. They stay in the log
(`Operation.active = false`), because "proposed, then undone" is valuable training signal
(VISION principle 5). Operations that no longer apply on replay (e.g. an added member on a
frame that has disappeared) are skipped with a log warning.

**Hand edits are keyed by stable member ids** (ADR 007):

- `override_member`: thickness, web height, profile, material, frame (moves a transverse
  member to another frame) or position (moves a longitudinal plane). Overrides merge per
  field. The member lists them in `overridden`.
- `delete_member` / `restore_member`.
- `add_member`: id `manual:<seq>`, assigned by the server so replay is deterministic.
  Transverse members are placed **on a frame number**, longitudinal ones on a y/z plane.

Because transverse members are tied to frame numbers and not x positions, **a hand change
survives a new frame spacing**: the member keeps its overrides and follows its frame. A
member moved or added onto a frame replaces whatever the generator puts there.

**ASSUMPTION:** a moved or added transverse member follows its frame number when spacings
change (rather than staying at a fixed x). That is how frame-referenced drawings behave.
Confirm with the client.

## Consequences

- Replay is pure Python and takes milliseconds; geometry is cached per member shape
  (ADR 007), so undo/redo of a scantling change costs no OCCT work.
- Detail features and production parts (ADR 008) will attach to member ids in the same way.
- Persistence is still files per shell. Postgres with projects comes when multi-user
  arrives; the log format doesn't change.
