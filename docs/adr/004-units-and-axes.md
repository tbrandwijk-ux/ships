# ADR 004: Units and axes

- Status: accepted
- Date: 2026-12-09

## Decision

- **Internal length unit: millimetre.** OCCT converts STEP/IGES to mm on import, and mm is
  the norm in shipbuilding drawings and scantlings. Areas and volumes are reported in m2/m3
  and labelled.
- **Ship axes:** x forward, y to port, z up. Right-handed.
- **Origin: the model's own zero point**, as it comes in from the file (confirmed by the
  client, 2026-12-09). In practice that is usually the aft perpendicular on the baseline and
  centreline. Keel does not move imported geometry. Frame 0 is at x = 0, frame numbers
  increase forward and are negative aft of x = 0 (ADR 006). The service warns when x is not
  the longest dimension.
- **Tessellation for the browser:** binary glTF in metres, Y-up (glTF convention). The web
  client rotates it back to ship axes, so scene coordinates equal ship coordinates in metres.

## To confirm with the client

- Origin convention: aft perpendicular or midship? Frame numbering from the AP?
