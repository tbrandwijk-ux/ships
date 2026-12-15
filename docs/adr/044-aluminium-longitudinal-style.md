# ADR 044: Aluminium longitudinal style

Status: accepted (2026-12-15)

## Context

Thomas shared a reference construction of an aluminium superyacht midship block (Rhino). It
must stay private: the file, any conversion of it, its renders and its measurements as data
are never committed. He confirmed (2026-12-15):

- It is aluminium: plating 5083 H111 or H321, profiles 6060 or 6082.
- Aluminium is usually built without collar plates.
- Keel should generate this kind of structure and detailing automatically.

The classic generator (ADR 007-043) builds a steel arrangement: a frame on every station,
web frames every few frames with brackets, plate floors, bulkheads with collars. The
reference is different:

- Longitudinally framed everywhere.
- Web rings on every second station and nothing between them.
- A double bottom.
- Flanged lightening holes.
- Tight slots.

## Decision

A generator style, `GeneratorParams.style`:

- `classic`: the existing behaviour.
- `aluminium_longitudinal`: a post-pass over the classic plan (`structure/plan.py`,
  `aluminium()`).

When the style is not set, it follows from material aluminium plus longitudinal framing in
every zone, so the Setup question "Aluminium yacht" sets it. The preset sets:

- Stations every 600 mm, with a web ring on every second one.
- Longitudinals every 300 mm.
- Drain holes and scallops R35.

Every value below is an editable default and an ASSUMPTION, calibrated on the reference.
Depth-relative values are fractions of the moulded depth D and beam B.

| Part                       | Default                                                                                |
| -------------------------- | -------------------------------------------------------------------------------------- |
| Plating                    | bottom 8 (up to tank top + 0.15 D), side 6, deck 5, bulkheads 5 mm                     |
| Web rings                  | continuous, 5 mm, 250 mm deep, corner radius 500, face plate 120x12 above the tank top |
| Double bottom              | tank top at 0.32 D, 7 mm, FB 90x8 under it every longitudinal spacing                  |
| Floors                     | the web ring filled down to the shell below the tank top, intercostal at girders       |
| Watertight floors          | 7 mm, every 4th web ring, closed; bottom longitudinals and girders end there           |
| Girders                    | centre girder 8 mm, side girders 7 mm at ±0.155 B, up to the tank top                  |
| Keel brackets              | 10 mm, both sides of the centre girder on every station without a web ring             |
| Longitudinals              | bottom FB 120x12, side FB 80x8 (above tank top), deck T 50x4+18x4                      |
| Deck girders and pillars   | T 220x5+80x10 at ±0.14 B; tube pillars Ø102x6 every 2nd web ring                       |
| Bulkheads                  | side and deck longitudinals end at bulkheads: no penetrations, no collars              |
| Lightening holes           | one per bay between girders, corner radius 150, face flange 60x6                       |
| Tank top                   | manholes Ø500 every 2nd web bay, slot welds 20x70 above web rings between stiffeners   |
| Slots                      | clearance 1 mm (tight, with a lug)                                                     |
| Plate widths               | bottom/side 2000, deck 3000; butts midway between stations                             |

New member kinds:

- `tank_top`.
- `pillar`.

New detail kinds:

- `lightening`.
- `manhole`.
- `slot_weld`.

The shell plating is split at `bottom_to_z_mm` into `plate:bottom` and `plate:hull`, each
with its own thickness.

`scripts/compare_reference.py` compares a generated structure with a reference .3dm. It
compares plate-thickness area shares and flat-bar sizes. The reference is read from a local
path given at run time and nothing from it is written. `testdata/hulls/aluminium_block.step`
is a generic V-bottom block of our own for tests, not the reference hull.

## Not yet

Follow-ups:

- Longitudinals stay on y and z planes. The reference has them normal to the shell along
  the girth, which needs oblique planes.
- Margin plate and its brackets.
- 4 mm tripping plates between web rings.
- Oval holes in deck webs.
- End brackets of deck longitudinals at bulkheads.

## Consequences

- Steel models are unchanged; the classic path fills the new plan fields with neutral
  values.
- The member mesh cache version is raised to 9.
