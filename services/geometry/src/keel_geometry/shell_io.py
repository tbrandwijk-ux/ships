"""Reading hull files into OCCT shapes.

OCCT converts STEP/IGES lengths to millimetres on import (xstep.cascade.unit default),
which is our internal unit (ADR 004).
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from build123d import Compound, Shape, import_step
from keel_schema import HullFormat
from OCP.IFSelect import IFSelect_RetDone
from OCP.IGESControl import IGESControl_Reader, IGESControl_Writer

STEP_SUFFIXES = {".step", ".stp"}
IGES_SUFFIXES = {".iges", ".igs"}


class UnsupportedFormatError(ValueError):
    pass


class ImportFailedError(ValueError):
    pass


def detect_format(filename: str) -> HullFormat:
    suffix = Path(filename).suffix.lower()
    if suffix in STEP_SUFFIXES:
        return HullFormat.STEP
    if suffix in IGES_SUFFIXES:
        return HullFormat.IGES
    raise UnsupportedFormatError(
        f"Unsupported file type '{suffix or filename}'. "
        "Upload STEP (.step/.stp) or IGES (.iges/.igs)."
    )


def read_iges(path: Path) -> Shape:
    reader = IGESControl_Reader()
    if reader.ReadFile(str(path)) != IFSelect_RetDone:
        raise ImportFailedError("IGES file could not be read.")
    reader.TransferRoots()
    shape = reader.OneShape()
    if shape is None or shape.IsNull():
        raise ImportFailedError("IGES file contains no geometry.")
    return Compound(shape)


def write_iges(shape: Shape, path: Path) -> None:
    writer = IGESControl_Writer("MM", 1)  # 1 = BRep faces (not trimmed surfaces)
    writer.AddShape(shape.wrapped)
    writer.ComputeModel()
    if not writer.Write(str(path)):
        raise RuntimeError(f"Failed to write IGES to {path}")


def read_shape(path: Path, fmt: HullFormat) -> Shape:
    try:
        if fmt is HullFormat.STEP:
            shape: Shape = import_step(path)
        else:
            shape = read_iges(path)
    except ImportFailedError:
        raise
    except Exception as exc:  # OCCT raises a mix of exception types
        raise ImportFailedError(f"{fmt.value.upper()} file could not be read: {exc}") from exc
    if not shape.faces():
        raise ImportFailedError("The file contains no surfaces (faces).")
    return shape


def read_bytes(data: bytes, filename: str) -> tuple[Shape, HullFormat]:
    fmt = detect_format(filename)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"upload{Path(filename).suffix.lower()}"
        path.write_bytes(data)
        return read_shape(path, fmt), fmt
