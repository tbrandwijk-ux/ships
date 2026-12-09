# ADR 010: Members as solids, finer hull mesh, CAD-style display

- Status: accepted (client feedback after iteration 3)
- Date: 2026-12-09

## Context

Up to iteration 3, members were faces in their moulded plane. A frame with an HP profile
showed as a flat band, so a profile's real section wasn't visible. Without real solids,
thickness corrections (planned for the detail phase, ADR 008) can't be added later. The client
also found the display too flat and asked for a more realistic, Onshape-like look. A third
point: the hull mesh was too coarse. Grid lines looked smooth, but the hull surface was
visibly faceted.

## Decision

**The moulded line stays the source, and every member is generated as a solid from it.**

### Plates on planes (bulkheads, web frames, girders)

- The face in the moulded plane is extruded along the plane normal by the plate thickness.
- Web frames first keep a band of the web depth along the boundary.

### Profiles (frames, longitudinals)

- The web is the band from the moulded line to depth `h`, extruded by `tw`.
- The flange or bulb is the band at the top of the web, of depth `tf`, extruded by its width.
- In a planar member every part of the profile section is a rectangle in (inward offset,
  normal) coordinates. This is therefore exactly the section swept along the moulded line,
  without a general sweep.
- ASSUMPTION: an HP bulb is an equivalent rectangle 3.5 `tw` wide and 0.12 `h` deep. That
  adds about 0.3 `h·tw`, which is within about 10 % of the EN 10067 bulb areas. The same
  shape will be used for section properties in the rule check.

### Shell and deck plating

- Each shell face is thickened by the plate thickness (`Solid.thicken`).
- OCCT can't offset some large B-spline faces (degenerate edges at a bow or stern; both hull
  faces of the superyacht). Those are thickened on their mesh instead: the surface, its
  offset along vertex normals, and walls along the borders. This is display-only, and their
  volume counts as area × thickness.

### Thickness side

Plating side was **decided by the client** (2026-12-09): the skin model is always the outer
side of the plating. So `GeneratorParams.plating_side` defaults to `inside`. Shell and deck
plating are thickened inward, and webs start one shell thickness in from the model surface.
`outside` is kept for models drawn on the moulded line, where the plating goes outward and
webs start on the model surface.

Transverse members were **decided by the client** too (2026-12-09): bulkheads, web frames
and frames take their thickness (frames: web and bulb) **towards the keerspant**
(`GeneratorParams.turning_frame`). Members on the keerspant itself are centred. Without an
input, the keerspant is the frame nearest the widest hull section (`widest_section_x`: the
middle of the plateau where the half-breadth stops growing and starts shrinking).

The remaining sides are ASSUMPTIONS, asked to the client:

| Member                                   | Thickness side            |
| ---------------------------------------- | ------------------------- |
| Bottom and deck longitudinals (y planes) | Towards the centreline    |
| Side longitudinals (z planes)            | Downwards                 |
| Centre girder                            | Centred on the centreline |
| Side girders                             | Towards the centreline    |

These rules are applied after hand edits (`plan.orient`), so moved and added members follow
them too.

### Other details

- Planar faces are clipped to the zone or girder height **before** extrusion. 2D clipping is
  far cheaper than booleans on solids.
- Inward offsets are computed once per depth per face, on a 150 mm polygon through the
  section (sag under 2 mm at R = 2 m). That is about 5x faster than offsetting the exact
  B-spline, which also fails on about a quarter of curved sections. The exact offset is now
  the fallback.
- Section wires that make no face (tangent touches) are dropped. Before this, 4 members of
  the superyacht were skipped.
- The geometry cache key now includes thickness, profile, side and web start, so a changed
  scantling rebuilds only that member.
- `Member.volume_m3` is reported, and the member card shows a weight. ASSUMPTION: density
  7850 kg/m³ for steel and 2700 kg/m³ for aluminium.

### Hull mesh

- Tessellation is now 5e-5 of the diagonal (about 5 mm on a 100 m ship) and 0.1 rad.
  Before, it was 1e-4 and 0.2 rad. 2e-5 / 0.05 was tried, but it blows up on large B-spline
  faces (50 s and 12 MB for the superyacht).
- The display mesh and the slicing mesh use the same settings, so grid lines lie on the
  shaded surface.
- Stored shells carry `mesh.version`. Older ones are re-tessellated the first time they are
  requested.
- `VesselState.key` includes a generator version, so cached structures are rebuilt.
- Members use a coarser mesh (3e-4 of their own size, 0.15 rad), because they are many and
  mostly flat. Any earlier triangulation is cleared first, because BRepMesh keeps a finer one.

### Display

- Vertex normals in the member glTF: smooth within a B-rep face, sharp at plate edges.
- Triangles of reversed faces are flipped, so normals point out of the solid.
- A studio environment map (three's `RoomEnvironment`, generated locally with no HDR
  download), a key light and a fill light.
- Slightly metallic materials.
- Dark feature edges (crease above 25°, and open borders) on members and hull.
- A light gradient background.

## Consequences

- Cold generation with 4 workers:
  - 20 m yacht: about 3 s, against about 5 s before.
  - 50 m superyacht: about 16 s.
  - Edits stay incremental through the cache.
- The member glTF is 2 MB (yacht) to 6 MB (superyacht) uncompressed, and served with GZip.
- Exact profile sweeps along curved shells, and girth-based longitudinals, are still open.
  Longitudinals are still planar rings (ADR 007).
- Detail features (weld holes, drain holes, cut-outs) can now be cut from the solids in the
  detail phase.
