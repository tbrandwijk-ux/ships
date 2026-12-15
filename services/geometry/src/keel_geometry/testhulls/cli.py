"""Write the analytic test hulls to testdata/hulls (STEP and IGES)."""

from __future__ import annotations

import sys
from pathlib import Path

from build123d import export_step

from keel_geometry.shell_io import write_iges
from keel_geometry.testhulls.alu_block import alu_block
from keel_geometry.testhulls.midship import midship_block
from keel_geometry.testhulls.superyacht import superyacht
from keel_geometry.testhulls.wigley import wigley
from keel_geometry.testhulls.yacht import yacht


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("testdata/hulls")
    out.mkdir(parents=True, exist_ok=True)
    hull = wigley()
    export_step(hull, str(out / "wigley.step"), timestamp="2026-01-01T00:00:00")
    write_iges(hull, out / "wigley.iges")
    export_step(yacht(), str(out / "yacht20.step"), timestamp="2026-01-01T00:00:00")
    export_step(midship_block(), str(out / "midship.step"), timestamp="2026-01-01T00:00:00")
    export_step(superyacht(), str(out / "superyacht.step"), timestamp="2026-01-01T00:00:00")
    export_step(alu_block(), str(out / "aluminium_block.step"), timestamp="2026-01-01T00:00:00")
    print(f"wrote the test hulls (incl. aluminium_block.step) to {out}")


if __name__ == "__main__":
    main()
