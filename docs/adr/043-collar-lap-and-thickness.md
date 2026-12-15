# ADR 043: Collar lap and thickness

Status: accepted (2026-12-15)

## Context

ADR 042 added collar plates where longitudinals pass a watertight bulkhead, with a fixed
40 mm lap and the bulkhead's thickness, both marked ASSUMPTION. Asked to confirm, Thomas
answered (2026-12-15): follow standard shipbuilding rules.

## Sources

- IACS Common Structural Rules for Bulk Carriers and Oil Tankers (CSR), Part 1 Chapter 12
  Section 3 "Design of weld joints", 4 Other types of joints:
  - 4.1.2: lap joints overlap at least 3 and at most 4 times the as-built thickness.
  - 4.1.3: "for lugs and collars at cut-outs where stiffeners pass through webs and
    bulkhead plating, the overlap should be at least three times the lug thickness, need
    not be greater than 50 mm".
  - Read at https://www.imorules.com/GUID-29CF802E-3E00-447E-B6F1-52B6D876472A.html
- SSC-331 (Ship Structure Committee, design guide for structural details): tight collars
  show no design-attributed failures; gave no numbers for lap or thickness.
- No published rule for collar thickness was found. ShipConstructor and AVEVA ship the
  collar as a standard part whose thickness defaults to the plate it closes.

## Decision

- `GeneratorParams.collar_lap_mm` (default None = auto): auto lap = min(3 t, 50 mm), with
  t the collar thickness (`geometry.collar_lap`). Set a value to override.
- `GeneratorParams.collar_thickness_mm` (default None = the bulkhead's own thickness).
  ASSUMPTION: collar as thick as the bulkhead it closes, after common yard practice.
- Both shown in the Detail workbench under Rules when collars are on. Member cache version 8.

## Consequences

- A 10 mm bulkhead now gets a 30 mm lap instead of 40 mm; plates of 17 mm and up get 50 mm.
- Class rules for a specific vessel may ask for more; the values are editable per vessel.
