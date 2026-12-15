# ADR 042: Workbenches redesign, visible detailing, production ready

Status: accepted (2026-12-15)

## Context

Thomas (2026-12-15) found the UI "thrown together": selecting and editing a frame was poor,
"production ready" was unclear and detailing was invisible. Slots (about 10 mm), drain
holes (R50) and scallops (R35) were only cut into floors, with no list or layer, and there
were no collars. He approved a redesign concept (dark, tight, visible edit and drawing
tools), asked for the whole platform in English (DECIDED 2026-12-15; chat with him stays
Dutch) and for a light mode with a switch.

## Decision

### Shell

- Five workbenches in the top bar: Shell, Setup, Structure, Detail and Production. Each
  shows a status dot: green when done, amber when it needs attention, grey when not
  started (`workbench.ts`, `phaseStates`).
- A floating tool rail per workbench, with a tooltip and shortcut per tool:
  - Structure: Select V, Transverse bulkhead B, Longitudinal bulkhead L, Deck/platform P,
    Frame F, Longitudinal N, Sketch on plane K, Move G, Copy edits to a frame range C,
    Mirror M, Delete ⌫, Section at frame S.
  - Detail: Select V, Sketch cut-out K, Section at frame S.
- One inspector on the right. Its content follows the workbench and the selection:
  - Shell: checks.
  - Setup: the three questions inline, with Grid, Hull and Deckhouse tabs.
  - Structure: the selected member with scope "only this one / all of kind" and "All
    details".
  - Place and sketch forms.
  - Detail: counts and rules.
  - Production: readiness and blocks.
- A frame ruler at the bottom with every frame; web frames and bulkheads are marked. A
  click selects the strongest member on that frame and turns on the section view: a slab
  of about one frame spacing, looked at straight from fore. ← → step one frame.
- A context bar above the ruler acts on the selection: all of kind, ring, move, copy to…,
  mirror, sketch, isolate and delete.
- History and parts sit in a drawer (top bar). The assistant opens with Ask Keel / ⌘K.
- Removed: the step bar, floating dialogs, the status pill, the wizard modal, the section
  slider and the always-on prompt bar.
- Light and dark theme through CSS variables (`shell.css`). The theme is stored in
  `localStorage`; the default is the system setting.

### Detailing made visible

- Every member carries `marks` (`DetailMark`: kind and point): slots, collars, scallops,
  drain holes and cut-outs. The client draws them as dots at screen size, coloured per
  kind. The Detail workbench lists the counts per kind and highlights one kind.
- Collars (`GeneratorParams.collars`, default off): watertight bulkheads are slotted for
  passing longitudinals and get a collar plate. The collar is the slot widened by
  `COLLAR_LAP_MM` = 40, less the profile, one plate thickness thick. ASSUMPTION: 40 mm lap
  and collar thickness equal to the bulkhead thickness, after common yard practice; to be
  confirmed by Thomas.
- `Structure.open_penetrations` counts the slots in watertight bulkheads without a collar.

### Sketch on plane

- Drag a rectangle (with corner radius) or a circle on a planar member's plane. The result
  is a `Cutout` (centre u, v, width, height, radius in plane coordinates). It can be cut
  out of the member (`MemberOverride.cutouts`) or, on a transverse plane, made into a
  plate (`add_member` with y/z bounds).

### Mirror

- Mirror copies a hand-placed member to the other side (y → −y) by replaying its
  `add_member` with mirrored bounds. Generated members are already symmetric.

### Production ready

- The readiness checklist has five checks: every member is a solid, watertight bulkheads
  are closed, plates are within stock size, there are no model errors and blocks are set.
  The checks offer one-click fixes: "Add collars" and "Split oversize plates"
  (`GeneratorParams.split_oversize` splits plates wider than 1.15 × the stock width into
  strips).
- "Mark production ready" is a `mark_production_ready` operation. Any later operation
  clears it (`Structure.production_ready`).

### Language

- Member names, generated labels and server messages are in English. Ids keep their old
  tokens, so saved logs still apply. The assistant answers in the language of the prompt.

## Consequences

- `MEMBER_CACHE_VERSION` is 7: meshes are rebuilt once.
- The older cards (GridCard, StructureCard, MemberCard and PlaceTool) are embedded in the
  inspector unchanged, apart from translation. A later pass can restyle them fully.
