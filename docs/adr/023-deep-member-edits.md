# ADR 023: Deep edits of every member, part 1

Status: accepted (2026-12-11)

## Context

Thomas's product flow (ADR 021): after the wizard and the parametric settings, the user must be
able to change any single member: another profile on one stiffener, a different snipe, the
radius of one web frame, a hole, one bracket. Connections (ADR 022) split frames into side
frame, deck beam, floor and brackets _after_ hand edits were applied, so those parts could not
be edited yet.

## Decision

- Overrides stay keyed by member id (ADR 009). Part ids are stable: `beam:N`, `floor:N`,
  `bkt:deck:N`, `bkt:bottom:N`. After `connections.expand`, `edits.apply_parts` applies the
  overrides of those parts, so every generated member is editable with the same operation
  (`override_member`) and the same "back to generated" action.
- New override fields:
  - `arm_mm` for one bracket (thickness already existed).
  - `deck_connection` / `bottom_connection` on a frame (`frame:N`): turns one frame into a
    continuous web-frame ring, or drops a bracket. Precedence: the frame's own edit, then the
    last matching frame range, then the default.
  - A floor's `web_height_mm` moves the floor top of its whole ring (side frame and bottom
    brackets follow), so the parts stay connected.
- `Member` carries `arm_mm` (brackets) and the connection types (frames), so the member card
  shows and edits them.

## Next

Part 2: end details (snipe types per stiffener end), lightening holes and web-frame corner
radius, then copying an edit to other members and named templates (ADR 021 steps 4 and 5).
