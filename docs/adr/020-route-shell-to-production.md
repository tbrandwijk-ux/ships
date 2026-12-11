# ADR 020: The route from skin model to production

Status: accepted (Thomas, 2026-12-11: "je weet nu niet als user wat je moet doen")

## Context

ADR 019 added a four-step guide, but it stopped at "aanpassen". Thomas wants the whole flow
from a skin model to a detailed, production-ready structure to be visible, so the user always
knows where they are and what comes next.

## Decision

The step bar shows the full route, grouped by shipbuilding phase (ADR 008):

| Phase       | Step             | Built                                         |
| ----------- | ---------------- | --------------------------------------------- |
| Model       | Romp             | yes                                           |
| Model       | Raster           | yes                                           |
| Constructie | Hoofdconstructie | yes, except connections (brackets, web rings) |
| Constructie | Opbouw           | yes                                           |
| Detail      | Detaillering     | not yet                                       |
| Productie   | Productie        | not yet                                       |

- The route is data (`ROUTE` in `apps/web/src/guide.ts`): per step a goal and a list of items,
  each marked built or not. A step with no built items shows as "komt nog"; its dialog lists
  what it will do. As features land, only the `ready` flags change.
- Opbouw gets its own dialog: deckhouses with their member counts, superstructure material,
  and isolate per deckhouse.
- Build order follows the route: connections in the main structure first, then detailing,
  then production.
