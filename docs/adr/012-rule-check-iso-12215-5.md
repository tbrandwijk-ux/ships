# ADR 012: Rule check against ISO 12215-5 (metal, displacement mode)

- Status: superseded (2026-12-10). The client removed rule and class checking from Keel for
  now; the focus is creating and generating structure. The code was deleted; this record
  stays for when rule checks come back.
- Date: 2026-12-09

## Context

Iteration 4 adds a rule engine. For every member it shows the required scantling, the
present one, the utilisation and the working behind it, and the viewer colours members by
result. Class-society rules are out of scope for now (VISION §11). ISO 12215-5 (small
craft, up to 24 m) is the public standard that fits the first audience.

## Decision

**Code layout** (`keel_geometry/rules/`):

| Module            | Contents                                                                                                                                         |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| `iso12215.py`     | The formulas, one function each, named after the clause group (§7–§11), in kN/m², mm and N/mm²                                                   |
| `sections.py`     | Section properties of a stiffener with its attached plating, built as a stack of rectangles. The HP bulb is the equivalent rectangle of ADR 010. |
| `hydrostatics.py` | mLDC, LWL and BWL integrated from station sections of the shell mesh                                                                             |
| `check.py`        | Maps members to panels, spans and pressures, and produces a `RuleReport`                                                                         |

**Rule inputs that the shell doesn't carry are operations.** `SetRuleParams` holds the design
category, draft, displacement and speed. They are logged, undoable and visible to the AI
(iteration 5), like every other change. The report is cached per operation-log state.

**Result per check** (`RuleCheck`):

- member id and rule reference;
- location on the member;
- quantity: thickness, section modulus or shear area;
- required, present and utilisation;
- status: `ok` up to 0.9, `tight` up to 1.0, `fail` above 1.0;
- design pressure;
- a Dutch explanation with the numbers filled in.

A member is as good as its worst check, and that status drives the colour in the viewer.

**What is checked:**

| Member                | Check                                                                                                                   |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Shell plating         | Per zone in the water, at the zone's forward end (largest kL): a bottom panel and a side panel just above the waterline |
| Deck plating          | Per zone, deck pressure                                                                                                 |
| Watertight bulkheads  | 7 hB, on the lowest plate field                                                                                         |
| Frames and web frames | Section modulus and web shear area at the bottom pressure                                                               |
| Longitudinals         | Bottom: bottom pressure. Side: pressure at their height. Span is the web-frame spacing.                                 |
| Girders               | Bottom pressure over the girder spacing, at kL = 1                                                                      |

Members without a rule (e.g. a manual member without a profile) get no check.

**Hand calculations.** Two cases are worked by hand in `tests/test_rules.py` and checked
within ±2 %: a steel bottom plate (full pressure chain) and an aluminium flat bar on plating
(required and present section modulus and shear area). Wigley hydrostatics are checked
against the analytic 4/9 L B T within 1 %.

## The standard's text is not in the repository

The standard is paid and could not be retrieved while building this. The formulas were
transcribed from memory and cross-checked where public sources allowed. A 2022 thesis quotes
the 2019 base bottom pressure, kAR and the bottom-pressure minimums. Each function names its
clause group. **Every report carries a warning until someone with the standard has verified
these.** To verify:

- the k2 fit and its 0.5 cap above l/b = 2;
- kAR limits and kR;
- side-pressure minimum;
- metal design stresses: plating min(0.6 σuw, 0.9 σyw), stiffeners 0.7 σyw bending and
  0.4 σyw shear;
- bulkhead pressure 7 hB;
- metal minimum thicknesses. These are not implemented: no minimum thickness is applied yet.

## ASSUMPTIONS (to be confirmed by the client)

**Scope:**

- Displacement mode only, with nCG = 3 in kL.
- Faster craft (V/√LWL ≥ 5) get a warning, not a planing check.
- Ships over 24 m are checked anyway, with an "indicative" warning.

**Materials:**

- Steel is S235 (yield 235 N/mm², tensile 400 N/mm²).
- Aluminium is 5083-H111 welded (125 / 275).

**Defaults and factors:**

- Design category A.
- Draft is 0.4 × moulded depth, until set.
- Displacement comes from the hull volume to that draft × 1.025 t/m³.
- Speed is 2.43 √LWL kn.
- kR = 1.
- kAR minimum is 0.25 for hull and 0.4 for deck.
- Curvature factors kC = kCS = 1 (flat panels, conservative).

**Panels and spans:**

- Plating panels: b is the stiffener spacing (frame spacing in transverse zones, longitudinal
  spacing in longitudinal zones). l is the other grid spacing (longitudinal spacing, resp.
  web-frame spacing).
- Frames and web frames span half the moulded depth and carry bottom pressure. That is
  conservative for the upper half.
- Bulkhead plating spans the horizontal grid spacing, because bulkhead stiffeners aren't
  generated yet.
- Effective width of attached plating is min(s, 40 t).
- The moulded depth is the top of the hull section at midships, with deckhouses excluded.

## Consequences

- With these defaults the yacht passes almost everywhere. Its bulkheads fail because they
  have no stiffeners yet. The midship block is far out of scope and fails widely, as
  expected.
- Verifying the formulas is now a reviewable list, not a code hunt.
- Iteration 5 can use the report as feedback: the AI proposes an operation, the check runs,
  and the result goes back into the loop.
