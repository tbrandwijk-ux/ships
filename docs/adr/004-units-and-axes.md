# ADR 004: Units and axes

- Status: accepted, with assumptions to confirm (marked ASSUMPTION)
- Date: 2026-12-09

## Decision

- **Internal length unit: millimetre.** OCCT converts STEP/IGES to mm on import, and mm is
  the norm in shipbuilding drawings and scantlings. Areas and volumes are reported in m2/m3
  and labelled.
- **Ship axes:** x forward, y to port, z up. Right-handed.
- **ASSUMPTION:** origin at the aft perpendicular (x = 0) on the baseline/keel (z = 0), on
  the centreline (y = 0). Imported hulls are taken as-is in iteration 0; iteration 1 adds a
  way to set the origin and check the axes (the service already warns when x is not the
  longest dimension).
- **Tessellation for the browser:** binary glTF in metres, Y-up (glTF convention). The web
  client rotates it back to ship axes, so scene coordinates equal ship coordinates in metres.

## To confirm with the client

- Origin convention: aft perpendicular or midship? Frame numbering from the AP?
