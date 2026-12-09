# ADR 002: OpenCascade 8.0.1 via build123d/OCP, server-side

- Status: accepted
- Date: 2026-12-09

## Context

We need NURBS surfaces, surface/plane intersections, sewing, offsets, booleans and STEP/IGES
exchange. See docs/VISION.md section 3 for the comparison with Rust kernels and Manifold.

## Decision

- Kernel: **OCCT 8.0.1**, through **build123d 0.14.0** and **cadquery-ocp-novtk 8.0.1.1.0**
  (the no-VTK OCP build; we don't need VTK on the server). Both are pinned exactly in
  `services/geometry/pyproject.toml`.
- The geometry service is the source of truth for geometry. The browser only receives
  tessellations (binary glTF).
- We use build123d where it is convenient and drop to raw OCP (e.g. IGES, BRepCheck) where
  build123d has no wrapper.
- `occt-wasm` in the browser is postponed (backlog).

## Consequences

- The brief expected the Python bindings to lag on OCCT 7.x. They don't: OCCT 8.0.1 is
  available, so we start on 8.0 directly and skip a later migration.
- OCCT 8 renamed some APIs (e.g. `TopoDS.Shell_s` is gone). Examples online for OCCT 7 will
  not always work; tests catch this.
- The OCP wheel needs `libGL` at import time even without VTK; the service image installs
  `libgl1`.
- Upgrading OCP/build123d is a deliberate change: bump the pins, run the regression set,
  note timings.
