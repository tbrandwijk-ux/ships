# ADR 014: From generator to design and engineering program (phases)

- Status: accepted. Phase A is built, and so is the first step of B (an offset from the frame). Later phases follow as separate PRs.
- Date: 2026-12-09

## Context

The client wants Keel to become a full design and engineering program for ship structure,
not only a generator. Every structural part must be placeable (x, y, z) and movable by
grabbing it. The reference is how established tools handle four questions: how geometry is
**created**, how it is **drawn on a plane**, how it is **changed**, and how **automatically
generated** geometry is changed parametrically (locations, overrides).

How the reference tools answer these questions (summary, from public product material):

| Tool                       | Create                                                                                                    | On a plane                                                      | Change                                                                  | Generated geometry                                                            |
| -------------------------- | --------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Cadmatic Hull              | Topological model: plates and stiffeners bounded by references to the hull surface, decks and other parts | Work on frame, longitudinal and deck planes of the ship grid    | Edit a part's properties or its references; dependent parts update      | Rule-based standard parts (brackets, cutouts, end cuts) regenerate on change  |
| ShipConstructor (AutoCAD)  | Planar groups (frame, bulkhead, deck) holding plates and stiffeners in a 2D drawing per plane             | Draw boundaries on the planar group in 2D, the 3D model follows | Grips and properties; stock and profile catalogues                      | Construction lines and grid references; parts follow when the reference moves |
| ExpressMarine (Rhino)      | Parametric parts in Rhino, mixed with plain Rhino geometry                                                | Sketch curves on planes or the hull and turn them into parts    | Change parameters of a part or move its defining curves                 | Parametric parts re-evaluate; plain geometry stays as drawn                   |
| Siemens NX Ship Structures | Feature-based structure on a ship grid (frames, longitudinals, decks), systems and detail features        | Sketch on grid planes                                           | History of features, each with parameters; edit and replay              | Ship grid drives locations; renumbering a grid moves the dependent features   |
| Onshape                    | Features in a history tree (sketch, extrude, ...) with variables                                          | Sketch on a plane or face, with constraints and dimensions      | Edit a feature in the tree, the rest replays; drag with a triad (gizmo) | Configurations and variables; parts derived from inputs update on change      |

The common pattern: **a grid of reference planes, parts that refer to it, a history (feature
list) of operations, properties per part, and direct manipulation (drag) that writes the
same parameters as the property form.** Keel already has the grid, the operation log and
per-member overrides; it lacks placement in all directions, a visible feature list, drawing
on planes and references between parts.

## Decision: phases

**A. Workable modeller (this PR).**

- Layout like Onshape:
  - a toolbar (load, structure, undo/redo, fit, grid, section, rule colours);
  - a feature list on the left (hull, grid, structure, rules, then members by kind);
  - one property panel on the right for whatever is selected;
  - the prompt bar at the bottom.
- Section view: a clip plane on an x position, solid caps, and opaque plating. It shows the
  real plate thickness.
- Move: an arrow on the selected member along its plane normal. Transverse members snap to
  frames, longitudinal members and girders to 10 mm. The drag writes the same
  `override_member` operation as the number fields, so it can be undone and survives
  regeneration.
- Inputs: keerspant, girder positions (centre girder included), and shell, deck and bulkhead
  thickness.

**B. Free placement and references.**

- Transverse members get an offset from their frame (`MemberOverride.offset_mm`): they
  follow the frame when the spacing changes, and sit anywhere in between. **Built.** A drag
  snaps to a frame within 30 mm and otherwise moves in 5 mm steps. Longitudinal members
  already move freely (`position_mm`).
- Members can be bounded by other members instead of only the hull and deck (a girder ends
  at a bulkhead; a stringer runs between two web frames). Plan: references by id in the
  operation log, resolved in `plan.resolve`.
- Multi-select, and move or change several members at once.

**C. Drawing on a plane.**

- A 2D sketch mode on any frame, longitudinal or deck plane:
  - polylines and arcs, snapped to the hull section, grid and other members;
  - closed regions become plates (with thickness side);
  - open curves become stiffeners (with profile).
- Sketch dimensions are parameters in the log, so they can be edited later.

**D. Parametric generated geometry.**

- Every generated member exposes its parameters (position, extent, scantling).
  Overrides already work this way. Next steps:
  - ranges ("all frames Fr 20–40: HP 160x8");
  - variables shared between members;
  - a rule-based standard-part library (brackets, end cuts) as the first detail-engineering
    step (VISION: detail phase).

**E. Detail and production** (already in the roadmap, ADR 008):

- cutouts, weld and drain holes, seams;
- plate splitting and nesting.

## Consequences

- Phase A keeps the existing data model: no new operation types.
- Phase B changes the schema (offsets, references). Phase C adds a sketch entity. Each phase
  gets its own ADR when built.
- The AI agent (ADR 013) gets the same operations as the UI in every phase. Moving and
  sketching become available to it without extra work.
