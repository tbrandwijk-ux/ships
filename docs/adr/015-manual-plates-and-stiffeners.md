# ADR 015: Placing plates and stiffeners by hand

- Status: accepted
- Date: 2026-12-10

## Context

The client wants creating structure by hand and generating it to be one workflow: a member
placed by hand must behave like a generated one (same properties, drag, feature list).
`add_member` (ADR 009) could only add bulkheads, web frames and frames on a frame, from a
field in the structure card. Plates on longitudinal or horizontal planes (longitudinal
bulkheads, platforms, flats) and members that stop somewhere were not possible.

## Decision

- One toolbar tool, **Plaatsen**, opens a small popover (not a panel): plate or stiffener,
  on a frame (x), a longitudinal plane (y) or a horizontal plane (z). The position is typed
  or picked by clicking the model: on x it snaps to the nearest frame, on y and z to 10 mm.
- Mapping to member kinds, so nothing new is needed downstream:

  | What      | Frame (x)          | Longitudinal (y)        | Horizontal (z)        |
  | --------- | ------------------ | ----------------------- | --------------------- |
  | Plate     | `bulkhead` (Schot) | `bulkhead` (Langsschot) | `bulkhead` (Platform) |
  | Stiffener | `frame` (Spant)    | `longitudinal`          | `longitudinal`        |

- **Bounds**: `add_member` gets `from_frame`/`to_frame` (y and z planes), `y_min_mm`/`y_max_mm`
  and `z_min_mm`/`z_max_mm`. The member's moulded face is cut to that box before extrusion,
  like the existing zone clip. Frames are references: a platform between Fr 100 and 110 keeps
  spanning those frames when the spacing changes. Bounds along the member's own normal are
  rejected.
- **Bounds by reference** (`bound_refs`): each bound can instead be taken from another
  member's moulded plane, picked by clicking it in the model (⌖ next to the field). A
  y/z-plane member's fore and aft bounds come from x-plane members, y bounds from y-plane
  members, z bounds from z-plane members. The nearest member on the right plane under the
  cursor wins, so a platform behind see-through plating can be picked. The bound follows
  that member when it moves; a reference wins over a typed number; a reference to a deleted
  member is ignored. ASSUMPTION: the bound is the referenced member's moulded plane, not its
  thickness side.
- **Generated stiffening is cut around a placed plate** (`structure/trim.py`): the slab of a
  hand-placed plate (its thickness interval and bounds) is cut out of the moulded face of
  every generated frame, web frame, longitudinal and girder that crosses it, before
  extrusion. Solids don't overlap and weights don't count the crossing twice. ASSUMPTION
  (to confirm with the client): a placed plate is continuous and generated stiffening is
  intercostal at it; generated bulkheads, shell and deck plating are not cut.
- The new member is selected after placing, so its card opens and it can be dragged at once.
- Thickness side follows the existing rules (ADR 010): longitudinal bulkheads towards the
  centreline, platforms downwards (ASSUMPTION, same as side longitudinals).

## Consequences

- Placed members are ordinary operations in the log: undo/redo, AI agent and overrides work.
- Not yet: the opposite choice per crossing (placed member intercostal, generated one
  continuous), and cut-outs/collar plates where a continuous member passes through.
