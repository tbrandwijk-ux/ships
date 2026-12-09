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
- Faces that OCCT can't offset stay as surfaces and are logged.

### Thickness side

ASSUMPTIONS, asked to the client:

| Member | Thickness side |
|---|---|
| Plating | `GeneratorParams.plating_side`. Default `outside`: the model is the moulded line, which is the inner side of the plating (steel practice), so plating goes outward and webs start on the model surface. With `inside`, webs start one shell thickness in. |
| Transverse plates (bulkheads, web frames) | Towards amidships |
| Frames | Web and bulb towards aft |
| Bottom and deck longitudinals (y planes) | Towards the centreline |
| Side longitudinals (z planes) | Downwards |
| Centre girder | Centred on the centreline |
| Side girders | Towards the centreline |

These rules are applied after hand edits (`plan.orient`), so moved and added members follow
them too.

### Other details

- Planar faces are clipped to the zone or girder height **before** extrusion. 2D clipping is
  far cheaper than booleans on solids.
- Inward offsets are computed once per depth per face. The polygon fallback for failed
  B-spline offsets uses 150 mm chords, which gives a sag under 2 mm at R = 2 m.
- The geometry cache key now includes thickness, profile, side and web start, so a changed
  scantling rebuilds only that member.
- `Member.volume_m3` is reported, and the member card shows a weight. ASSUMPTION: density
  7850 kg/m³ for steel and 2700 kg/m³ for aluminium.

### Hull mesh

- Tessellation is now 2e-5 of the diagonal (about 2 mm on a 100 m ship) and 0.05 rad.
  Before, it was 1e-4 and 0.2 rad.
- The display mesh and the slicing mesh use the same settings, so grid lines lie on the
  shaded surface.
- Stored shells carry `mesh.version`. Older ones are re-tessellated the first time they are
  requested.
- `VesselState.key` includes a generator version, so cached structures are rebuilt.
- Members use a coarser mesh (1e-4 of their own size, 0.1 rad), because they are many and
  mostly flat.

### Display

- Vertex normals in the member glTF: smooth within a B-rep face, sharp at plate edges.
- Triangles of reversed faces are flipped, so normals point out of the solid.
- A studio environment map (three's `RoomEnvironment`, generated locally with no HDR
  download), a key light and a fill light.
- Slightly metallic materials.
- Dark feature edges (crease above 25°, and open borders) on members and hull.
- A light gradient background.

## Consequences

- Generation is slower: the yacht takes about 7 s cold, against about 5 s before. Edits stay
  incremental through the cache.
- The member glTF is larger: 2 to 8 MB uncompressed for the test hulls, and GZip-served.
- Exact profile sweeps along curved shells, and girth-based longitudinals, are still open.
  Longitudinals are still planar rings (ADR 007).
- Detail features (weld holes, drain holes, cut-outs) can now be cut from the solids in the
  detail phase.
