"""Write the analytic test hulls to testdata/hulls (STEP and IGES)."""

from __future__ import annotations

import sys
from pathlib import Path

from build123d import export_step

from keel_geometry.shell_io import write_iges
from keel_geometry.testhulls.superyacht import superyacht
from keel_geometry.testhulls.wigley import wigley


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("testdata/hulls")
    out.mkdir(parents=True, exist_ok=True)
    hull = wigley()
    export_step(hull, str(out / "wigley.step"), timestamp="2026-01-01T00:00:00")
    write_iges(hull, out / "wigley.iges")
    yacht = superyacht()
    export_step(yacht, str(out / "superyacht.step"), timestamp="2026-01-01T00:00:00")
    print(f"wrote wigley.step, wigley.iges and superyacht.step to {out}")


if __name__ == "__main__":
    main()
