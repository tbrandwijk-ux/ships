# ADR 006: Frame table, longitudinal planes and display sections

- Status: accepted for iteration 1
- Date: 2026-12-09

## Decision

**Frame table as zones of frame ranges.** A zone is `from_frame..to_frame` with one frame
spacing. Zone boundaries are always on a frame, and frame `f` sits at the sum of the spacings
from frame 0 (x = 0, ADR 004). This follows the usual shipyard frame table ("Fr 0-31 @ 650,
Fr 31-123 @ 700, ...").

**Changing a zone's spacing** (`set_frame_spacing`) keeps the zone about the same length: the
number of spacings becomes `round(old_length / new_spacing)`. The end nearest frame 0 stays
fixed, and zones further away shift and are renumbered. A zone that contains frame 0 keeps
frame 0 and adjusts both ends.

**Defaults (ASSUMPTIONS, user overrides them):**

- Frame spacing `450 + 2 L` mm (L in m), rounded to 50 mm and clamped to 300..900 mm.
- Three zones: aft 20 %, mid 60 % and fore 20 % of the length, until bulkheads exist.
- Longitudinal planes `y = k * s` (including the centreline) and `z = k * s`, with
  `s = 2 x` the frame spacing. Girth-based longitudinal spacing comes with the generator.
- Deck faces are faces whose centre normal is within ~18 degrees of +z and that lie in the
  upper half of the shell. Everything else is hull.

**Operations.** Grid changes are typed operations (`SetFrameSpacing`,
`SetLongitudinalSpacing`, `ResetGrid`), discriminated on `kind`, posted to
`/api/shells/{id}/operations`. Each one is appended to an operation log with
`author = human`. The AI agent (iteration 5) will post the same operations.

**Display sections on the triangulation, not the B-rep.** Exact OCCT plane sections cost
25-60 ms per plane on the Wigley hull (8 s for 150 frames, 3.4 s on 4 threads), which is too
slow for live editing. The lines are cut from OCCT's own triangulation instead (chordal
deviation 1e-4 of the diagonal), with numpy, and chained into polylines through shared mesh
edges. That takes about 250 ms for the whole Wigley grid (164 planes), and the measured girths
match the analytic ones within 0.05 %. Exact sections will be used where geometry is
generated (members, iteration 2), cached per plane.

## Consequences

- Persistence is still per shell on disk (`grid.json`, `operations.jsonl`, `trimesh.npz`).
  It moves to Postgres with projects in iteration 3.
- The grid view is about 0.4 MB of JSON for a 100 m ship. It is gzip-compressed on the wire.
