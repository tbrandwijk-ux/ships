# ADR 041: Production in 3D: plate splitting and block division

Status: accepted (2026-12-14)

## Context

Thomas (2026-12-14): production in Keel means plate splitting (seams, plate sizes) and
block division, in 3D only. No DXF, no flat or unfolded plates, no nesting: those are
handled elsewhere.

## Decision

- `GET /api/shells/{id}/production` returns a `Production` for the current state, cached
  per state key (`structure/production.py`):
  - Butts: 300 mm fore of a frame, spread evenly over the length so no plate is longer than
    `plate_length_mm` (default 6000).
  - Seams: one `plate_width_mm` (default 2000) apart along the midship girth from a keel
    strake centred on the centreline, up to the deck edge. Each seam is a plane through
    its girth point: y = const where the section is flatter than 45 degrees, z = const
    where it is steeper. Deck seams are planes y = const. Strakes are lettered from the
    keel (A = keel strake, P/S for port and starboard), deck strakes DA, DB..., end faces
    such as the transom T.
  - Plates: the plating is triangulated and split into triangles of at most 250 mm; every
    triangle belongs to one butt interval and one strake. Area, length and mean width per
    plate; plates over the plate size are listed (`oversize`).
  - Blocks: block butts are every k-th plate butt (k plates fit in `block_length_mm`,
    default 12000), so blocks hold whole plates; a short last block joins the previous one
    when that still fits.
  - Seam, butt and block-butt lines are plane sections of the plating, sent as polylines.
- Client (`Productie` in the toolbar): seams and butts drawn on the model, block butts in
  orange, members coloured per block (by the middle of their box), a card with blocks,
  frames and steel weight (each member's weight split over blocks by its length in them),
  plate counts, plates over size, and the three sizes (set_generator_params, so undoable).

ASSUMPTIONS, to confirm with Thomas: planar seams from the midship girth; butts 300 mm
fore of a frame; plate 6000 x 2000 and block 12 m defaults; blocks are transverse slices
of hull and deckhouses together (no separate deckhouse or double-bottom blocks yet).

## Consequences

- Plates that do not fit (aft sections of a wide transom, flared bows) show up as
  oversize: the user then adds a seam by changing the width, or accepts a stealer.
- Member solids are not split at seams or block butts; that is for a later step when the
  yard's rules for seam placement relative to stiffeners are known.
