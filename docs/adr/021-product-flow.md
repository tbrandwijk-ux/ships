# ADR 021: Product flow — skin, wizard, parameters, solids, two edit levels, templates

Status: accepted (Thomas, 2026-12-11)

## Context

Thomas described the lean way the reference packages (Cadmatic, ShipConstructor, AVEVA,
NX, Onshape) work together, and how Keel should work:

> Je hebt een huid. Een kleine wizard met vragen die de standaard manier van de constructie
> bepaalt, misschien ook een verschil tussen romp en opbouw. Vervolgens kan je al die
> parameters bijsturen. Dan laat het systeem de hele solid constructie zien. En dan kan je nog
> editen: op hoger niveau parametrisch, of dieper, bijvoorbeeld 1 frame, de radius van het
> webspant, een gat, een uitsparing of andere detaillering. En dat kopiëren naar andere frames,
> of opslaan als een soort frame template.

## Decision

The product flow, in this order, is the backbone of the UI (step bar, ADR 019/020):

1. **Skin**: load the skin model (hull and deckhouses, ADR 017).
2. **Wizard (Opzet)**: a few questions set the default structural arrangement, separately for
   hull and superstructure. Every question has a researched default and a one-line reason.
   Answers become ordinary generator parameters and grid operations (operation log, ADR 009),
   so the wizard can be re-run and every answer is undoable.
3. **Parameters**: all wizard answers and more stay editable in the Hoofdconstructie and
   Opbouw dialogs (ranges, spacings, types, profiles).
4. **Solid structure**: always live (ADR 016), real solids (ADR 010).
5. **Edit, two levels**:
   - _High level, parametric_: change a parameter for a range (zone, frames n..m, all web
     frames), e.g. connection type, profile, spacing.
   - _Detail level_: any single member of any type, not only frames (Thomas, 2026-12-11):
     one stiffener gets another profile or another snipe/end detail, one web frame another
     corner radius, a plate a hole or cutout, one bracket another size. One generic
     mechanism for all kinds: a parameter override plus detail features on the member,
     stored by member id (ADR 009). Brackets and other connections are generated
     automatically and are ordinary members, so they are editable the same way.
6. **Reuse**: copy a member's edits to other members of the same kind (pick or range), or
   save them as a named **template** (e.g. a frame template) that can be applied to members
   and survives regeneration.

## Slices (each a small merged PR with a screenshot)

1. Wizard for hull and superstructure (questions on existing parameters).
2. Connections in the main structure: floors, deck beams, brackets vs. continuous rings, per
   range (ADR 022, researched defaults).
3. Generic detail edits on any member: profile, end detail (snipe), corner radius, holes,
   bracket size.
4. Copy to other members and templates.
5. Detailing (slots, scallops and drain holes, collars, seams), then production.
