# ADR 026: Snipes at stiffener ends

Status: accepted (2026-12-11)

## Context

Thomas (ADR 021): one stiffener must be able to get "another snipe detail". A snipe cuts the
free end of a profile at an angle. This avoids a hard spot and leaves a small toe at the shell
for the weld.

## Decision

- `MemberOverride.snipe_angle_deg` and `snipe_toe_mm` apply to every member with a profile:
  frames (side frame and deck beam parts), deck beams, longitudinals and stiffeners.
  `snipe_angle_deg` 0 means square ends. The toe defaults to 15 mm (ASSUMPTION, a common toe
  height of 10–20 mm in yard standards).
- Free ends are the planes where the member is cut off:
  - the x-range ends of longitudinals;
  - for a split frame ring (ADR 022), the floor top and the deck-beam underside;
  - for a deck beam, its ends at the side.
- Geometry (`geometry._snipes`): at each end, the web's end edge gives the shell point and the
  top point. The removed triangle starts at the toe and rises at the snipe angle to the shell.
  It reaches 60 mm past the web top, so the flange or bulb is cut too. The triangle is cut
  from every layer before extrusion.
- Both ends are sniped. A choice per end comes later, when end connections (bracketed,
  lapped, free) are modelled per end.

## Sources

AVEVA Hull documents snipes and bracket toes as parametric end cuts on profiles (an angle
and a toe height). Cadmatic and ShipConstructor work the same way, with an end-cut catalogue
per profile end. The defaults here are editable starting points, not rule values.
