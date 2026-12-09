# ADR 007: Deterministic structure generator

- Status: accepted for iteration 2
- Date: 2026-12-09

## Context

The shell (hull + decks, closed) is the input and the main structure is the output (VISION
section 2). The generator must be deterministic, so the AI agent (iteration 5) only sets
parameters and operations and never draws geometry itself.

## Decision

**Two steps.**

1. _Plan_ (`structure/plan.py`, pure Python): from the bounding box, the grid and about
   10 `GeneratorParams` it decides which members exist, where they are, and their scantlings.
   It is fast and fully unit-tested without the kernel.
2. _Geometry_ (`structure/geometry.py`, OCCT): each planar member is the section of the
   closed shell solid with its molded plane. Frames, web frames and longitudinals keep a band
   of their depth along hull and deck (an inward 2D offset of the section's outer wire,
   with a fine polygon as fallback when OCCT's B-spline offset fails). Longitudinals are
   clipped to the zones that are framed longitudinally, and girders to their height above
   the keel. Shell and deck plating are the shell faces.

**Members** carry molded geometry plus attributes (`Member`: kind, plane, zone, frame,
thickness or `Profile`, material, area). Ids are stable and readable (`frame:42`,
`web:40`, `bhd:12`, `long:y:1300:<x0>`, `girder:0`). That makes overrides (iteration 3) and
the AI log work.

**Display:** members are faces without thickness, written to a binary glTF with one node per
member (id in the node extras) and one colour per kind. That is the "simple solid view" for
now; real thickness and profile shapes come with detail engineering (ADR 008).

**Speed:** member geometry is built in a spawn-based process pool (`KEEL_GEOMETRY_WORKERS`,
default up to 4) and cached per member shape, so changing a thickness or material does not
recompute geometry. Measured: midship block 0.1-0.3 s; 20 m yacht ~4 s (cold, including
worker start-up).

## Defaults (ASSUMPTIONS, placeholders until the rule engine, iteration 4)

| Parameter            | Default                                                                                                                                      |
| -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Structural system    | Longitudinal in the mid zone when L ≥ 60 m; otherwise transverse                                                                             |
| Web frames           | Every 4 frames from the zone start; height 0.1 D (≥ 200 mm)                                                                                  |
| Bulkheads            | Collision at 0.065 L from the fore end, aft peak at 0.08 L from the aft end; total 3 (L < 65 m), 4 (< 85 m), then +1 per 20 m, evenly spaced |
| Girders              | Centre girder; side girders at ±B/4 when B > 8 m; height 250 + 20 B + 50·0.6 D mm                                                            |
| Frame profile        | Smallest HP (steel) or FB (aluminium) of height ≥ 20 D + 60 mm                                                                               |
| Longitudinal profile | Smallest HP/FB of height ≥ 15 D + 60 mm                                                                                                      |
| Plating              | Shell 5.5 + 0.04 L mm, deck shell − 1, bulkheads shell − 1.5 (min 4); aluminium ×1.25                                                        |
| Longitudinal planes  | y-planes within 0.8 of the half-breadth (bottom and deck), z-planes between 0.15 D and 0.9 D (sides)                                         |

Members that don't intersect the shell (e.g. a side girder below a V-bottom) are left out
silently. Members that fail in OCCT are left out with a warning on the structure.

## Not yet

Double bottom and inner bottom, deck girders and pillars, brackets and end connections,
superstructure structure, girth-based longitudinal spacing, openings. See ADR 008 for the
phase they belong to.
