# ADR 008: Roadmap follows the shipbuilding design phases

- Status: accepted
- Date: 2026-12-09

## Context

The client sharpened the scope (2026-12-09): the starting point is a **complete shell
model**, including the superstructure. Hull design and fairing are out of scope. The first
focus is the **main structure**; detail engineering and production engineering come later.
The roadmap should follow how shipbuilding usually moves through its phases.

## The usual phases and what Keel does in each

| Phase                        | Output in practice                                                                                                                                                            | In Keel                                                                      |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| 1. Concept / basic design    | Lines plan, general arrangement, main dimensions                                                                                                                              | **Out of scope.** The faired shell model arrives from the client's own tools |
| 2. Basic (class) engineering | Main structure: frame and longitudinal system, bulkheads, girders, decks, plate thicknesses, profile sizes; midship section and scantling plans for class approval            | **Phase 1 of Keel: iterations 2-5** (generator, manual control, rules, AI)   |
| 3. Detail engineering        | Brackets and end connections, cutouts, weld holes (scallops), drain holes, air holes, collar plates, lightening holes, pillars, seams and butts, thickness offsets / knuckles | **Phase 2 of Keel**                                                          |
| 4. Production engineering    | Parts and assemblies, plate splitting to stock plate sizes, nesting, bevels, shrinkage and weld allowances, thickness corrections, marking, cutting data, bills of material   | **Phase 3 of Keel**                                                          |

## Decision

- Iterations 2-5 deliver phase 2 (basic engineering). Their output is the molded main
  structure with scantlings, rule checks and the AI loop.
- Detail and production engineering become their own iteration blocks after iteration 6
  (data). Until then they stay in the backlog.
- **The data model is kept ready for them now:**
  - Members stay _molded_ (molded line, thickness side later, scantlings as attributes).
    Detail and production results are **derived layers** on top of members. They are not
    edits of member geometry, so regenerating the main structure stays possible.
  - Planned entities (not implemented yet): `Connection` (bracket or end connection between
    two members), `Feature` (cutout, scallop, drain hole, collar on a member, parametric
    and positioned along the member's trace), `Seam`/`Butt` (plate split lines on shell and
    deck), `Part` (production piece cut from a member: contour, thickness, material, bevel,
    allowances, nest reference) and `Assembly`.
  - Stable, readable member ids (ADR 007) are what features, parts and the AI log refer to.
- Iteration 3 (overrides) must keep overrides on members, so they survive regeneration.
  Features and parts will later attach to members in the same way.

## Consequences

- No production output (nesting, DXF/NC) and no detail features until the main structure
  is solid. The backlog in VISION section 9 is regrouped by phase.
- Superstructure: the shell model includes it, so iteration 2+ must treat superstructure
  decks and walls as shell faces (deck plates, walls) and generate their main structure in
  a later step. For now the generator classifies faces only as hull or deck.
