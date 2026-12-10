# ADR 017: Basic input and superstructure structure

- Status: accepted
- Date: 2026-12-10

## Context

Until now the generator used only the largest solid of the skin model. Deckhouses were
shown as plating at best and got no structure. Iteration 8 of the plan ("basisinvoer en
opbouw") asks to recognise every part of the skin model and to generate deckhouse structure
on top of the main deck.

## Decision

`structure/superstructure.py` does three things, after the hull members:

1. **Bodies.** Every solid of the skin model is a body. The largest solid is the hull
   (shell and main deck), every other solid is a deckhouse, numbered from low to high
   (`house1`, `house2`, ...). Names from the STEP file are kept as `label`.
   `Structure.bodies` lists them, every `Member` carries its `body`.
2. **Reference planes.** `Structure.references` holds horizontal planes: baseline, tank
   top, main deck (top of the hull section at the keerspant) and floor and deck of every
   deckhouse. A floor that coincides with a lower plane (a house on a house) is not
   repeated.
3. **Deckhouse structure** per deckhouse:
   - deck (roof) plating and wall plating: the house faces thickened inward like the hull
     plating (ADR 010). Floor faces are left out: they are the deck below, which has its
     own plating;
   - a deck beam on every frame inside the house (x plane, ring band under the deck);
   - wall stiffeners on the side walls on the same frames, from the deck below to the
     underside of the deck beam, only where the house is at least 90 % of its maximum
     width (not in a rounded front);
   - vertical stiffeners on the front and aft walls in y planes, 600 mm apart, within the
     width of the house deck (a plane near a wall with tumblehome would run along it).

   Members are made with the existing planar recipe (section, band, extrude). To keep the
   band off the floor, the house is sectioned "extended": its floor faces extruded 1 m
   down and fused with it, so the walls run on below the floor and the band is clipped at
   the floor (new `z_min` clip next to `z_max`). A moved copy of the house would leave a
   step where the walls have tumblehome and makes 2D offsets fail.

`GeneratorParams.superstructure_material` sets the deckhouse material (None = hull
material). Deckhouse members can be deleted by id; moving and overriding them follows
with the free-placement work (ADR 014, phase B).

## ASSUMPTIONS (to be confirmed by Thomas)

- The largest solid is the hull; every other solid is a deckhouse standing on what is
  below it.
- Deckhouse material defaults to the hull material (a steel yacht with an aluminium
  superstructure is one parameter away).
- House plating 1 mm thinner than the main deck plating (min 4 mm), 25 % thicker in
  aluminium on a steel hull.
- Deck beams: smallest profile of at least 60 mm + 12 mm per metre of house width; wall
  stiffeners: at least 40 mm + 20 mm per metre of house height. Bulb flats in steel, flat
  bars in aluminium.
- Deck beams on every frame; front and aft wall stiffeners 600 mm apart.
- Tank top at the top of the bottom girders (girder height above the baseline). It is a
  reference plane only; inner-bottom plating comes with the main structure iterations.
- Main deck reference at the deck at side on the keerspant; sheer and camber are not
  described by one plane.

## Consequences

- The superyacht demo now shows structure in both deckhouses (about 65 deck beams and 100
  wall stiffeners), all real solids.
- Deckhouse members are cached per body like hull members; the first generation of the
  demo takes a few seconds longer.
- New member kinds `wall_plate`, `deck_beam`, `stiffener` (schema change).
