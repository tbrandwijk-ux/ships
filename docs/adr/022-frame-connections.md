# ADR 022: Frame connections — floors, deck beams, brackets

Status: accepted (Thomas, 2026-12-11: "hoe verbind je dek en huid en tanktop met knietjes of
met webframes"; he asked to research the answers instead of asking him)

## Context

Ordinary frames were one continuous ring from keel to deck. In practice a transversely framed
hull has a plate floor at every frame, a side frame, and a deck beam, joined at the corners
by brackets (knees); web frames form a continuous deep ring.

## Research

- MGN 628 Part 4 (UK MCA, steel and aluminium construction of small vessels): plate floors
  at every transverse frame, welded to the frames and shell (4.4.1); "frames are to be
  bracketed to deck beams, inner bottoms and tank tops" (4.8.4); beams bracketed to each
  frame (4.12.1); deep web frames with deep beams at heavy deck loads (4.8.2); floor depth
  per Table 4.20.4 (150 mm at 0.75 m depth up to 500 mm at 4 m).
- ICS rules for large yachts (Part 3, 612): bracket arm length from the stiffener section
  modulus and bracket thickness, "in no case less than 2 times the depth of the stiffener";
  brackets flanged when the free edge exceeds 40 t (604.5); if the bracket at the top of the
  floor is omitted, the frame section modulus goes up 75 % (604.6).
- Cadmatic Hull and AVEVA Marine model brackets as parametric standard parts that connect
  2–4 members, with type files holding the shape and a table of standard sizes; the user
  picks a type per connection and can change it per instance. Keel follows that model: a
  bracket is an ordinary member generated from a connection type.

## Decision

- New member kinds `floor` and `bracket`; hull deck beams use `deck_beam`.
- Per joint (`deck`: frame to beam, `bottom`: frame to floor) a `ConnectionType`: `bracket`
  (default for both), `continuous` (one ring, as before), `direct` (split, no bracket).
  Defaults on `GeneratorParams`, other types per frame range in `connection_ranges`.
- Geometry (connections.py, geometry.py): the frame's section is cut at the floor top and the
  deck beam underside. Floor = the section below the floor top, plate thickness. Bracket =
  the corner inside the ring's inner edge, cut off by a straight free edge between the two
  arm ends, both sides of the ship in one member.
- Defaults, all editable: bracket arm = 2.5 x the frame profile height (ASSUMPTION, rule
  minimum 2x); bracket thickness = frame web thickness, at least 6 mm (ASSUMPTION); floor top
  = girder top / tank top (ASSUMPTION); floor thickness = bulkhead thickness (ASSUMPTION).
- Web frames stay continuous rings. Flanges on bracket free edges come with detailing.
- The parts of one frame share one section: workers get contiguous runs of planes and keep
  the last sections and offsets (geometry.\_sections), so the extra members cost ~10 %.
