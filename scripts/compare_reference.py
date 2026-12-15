"""Compare a generated Keel structure with a private reference construction (ADR 044).

The reference is a Rhino .3dm file that must stay private: it is read from a local path
given at run time, never copied into the repository, and nothing from it is written to
disk. The output is a table on stdout: plate thicknesses (count and area share) and
profile sections in the reference next to the same in the Keel structure.

    uv run --with rhino3dm python scripts/compare_reference.py \\
        --reference ~/private/example.3dm --structure structure.json

``structure.json`` is the response of GET /api/shells/{id}/structure for the block Keel
generated on the same kind of hull.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

FLAT_BAR_MAX_MM = 200.0


def _plate_thickness(brep: Any) -> tuple[float, float, float] | None:
    """(thickness, area, width) of a plate-like brep: the distance between its largest planar
    face and the parallel face opposite it. None if it is not a plate."""
    planes = []
    for face in brep.Faces:
        ok, plane = face.TryGetPlane(0.01)
        if not ok:
            continue
        # Area estimate: the two largest sides of the face's bounding box (rhino3dm has
        # no area computation); good enough for an area share per thickness.
        bb = face.GetBoundingBox(True)
        sides = sorted((bb.Max.X - bb.Min.X, bb.Max.Y - bb.Min.Y, bb.Max.Z - bb.Min.Z))
        amp = sides[1] * sides[2]
        n = plane.ZAxis
        o = plane.Origin
        planes.append((amp, (n.X, n.Y, n.Z), (o.X, o.Y, o.Z), sides[1]))
    if len(planes) < 2:
        return None
    planes.sort(key=lambda p: -p[0])
    area, n, o, width = planes[0]
    for _, m, q, _w in planes[1:]:
        dot = n[0] * m[0] + n[1] * m[1] + n[2] * m[2]
        if abs(dot) > 0.999:
            t = abs(sum(n[i] * (q[i] - o[i]) for i in range(3)))
            if 1.0 <= t <= 40.0:
                return round(t, 1), area, width
    return None


def reference_table(path: Path) -> tuple[Counter[float], Counter[str]]:
    import rhino3dm  # type: ignore[import-not-found]  # only for this script

    model = rhino3dm.File3dm.Read(str(path))
    if model is None:
        raise SystemExit(f"cannot read {path}")
    plates: Counter[float] = Counter()
    profiles: Counter[str] = Counter()
    for obj in model.Objects:
        geo = obj.Geometry
        if isinstance(geo, rhino3dm.Extrusion):
            geo = geo.ToBrep(True)
        if not isinstance(geo, rhino3dm.Brep):
            continue
        found = _plate_thickness(geo)
        if not found:
            continue
        t, area, width = found
        if width <= FLAT_BAR_MAX_MM:
            # Narrow plates are flat bars: count them as profiles, like Keel does.
            profiles[f"FB {round(width)}x{t:g}"] += 1
        else:
            plates[t] += area / 1e6
    return plates, profiles


def keel_table(path: Path) -> tuple[Counter[float], Counter[str]]:
    data = json.loads(path.read_text())
    plates: Counter[float] = Counter()
    profiles: Counter[str] = Counter()
    for m in data["members"]:
        if m.get("profile"):
            profiles[m["profile"]["designation"]] += 1
        elif m.get("thickness_mm") and m.get("area_m2"):
            plates[round(float(m["thickness_mm"]), 1)] += float(m["area_m2"])
    return plates, profiles


def _share(c: Counter[float]) -> dict[float, float]:
    total = sum(c.values()) or 1.0
    return {k: 100.0 * v / total for k, v in c.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--reference", type=Path, required=True, help="private .3dm (local path)")
    ap.add_argument("--structure", type=Path, required=True, help="Keel structure JSON")
    args = ap.parse_args()
    ref_plates, ref_profiles = reference_table(args.reference.expanduser())
    keel_plates, keel_profiles = keel_table(args.structure)

    ref_share, keel_share = _share(ref_plates), _share(keel_plates)
    print("Plate thickness (mm)   reference area %   Keel area %")
    for t in sorted(set(ref_share) | set(keel_share)):
        ref, keel = ref_share.get(t, 0.0), keel_share.get(t, 0.0)
        if max(ref, keel) >= 0.5:
            print(f"{t:>8.1f}             {ref:>8.1f}        {keel:>8.1f}")
    print("\nReference flat bars (narrow plates): count")
    for name, n in ref_profiles.most_common(12):
        print(f"  {name:<24} {n}")
    print("\nKeel profiles: count")
    for name, n in keel_profiles.most_common(12):
        print(f"  {name:<24} {n}")


if __name__ == "__main__":
    main()
