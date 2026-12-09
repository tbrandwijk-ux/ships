"""FastAPI app for the geometry service."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from keel_schema import SCHEMA_VERSION, Shell

from keel_geometry.service import import_shell
from keel_geometry.shell_io import ImportFailedError, UnsupportedFormatError
from keel_geometry.store import ShellStore

logging.basicConfig(level=logging.INFO)

MAX_UPLOAD_BYTES = 200 * 1024 * 1024


def _ocp_version() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("cadquery-ocp-novtk")
    except PackageNotFoundError:
        return "unknown"


def create_app(store: ShellStore | None = None) -> FastAPI:
    app = FastAPI(title="Keel geometry service", version="0.1.0")
    shell_store = store or ShellStore()

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "schema_version": SCHEMA_VERSION, "ocp": _ocp_version()}

    @app.post("/api/shells", status_code=201)
    async def upload_shell(file: Annotated[UploadFile, File()]) -> Shell:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "File is larger than 200 MB.")
        try:
            return import_shell(data, file.filename or "upload", shell_store)
        except UnsupportedFormatError as exc:
            raise HTTPException(415, str(exc)) from exc
        except ImportFailedError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/shells/{shell_id}")
    def get_shell(shell_id: str) -> Shell:
        try:
            return shell_store.get(shell_id)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc

    @app.get("/api/shells/{shell_id}/mesh.glb")
    def get_mesh(shell_id: str) -> FileResponse:
        try:
            path = shell_store.mesh_path(shell_id)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc
        if not path.exists():
            raise HTTPException(404, "Shell not found.")
        return FileResponse(path, media_type="model/gltf-binary")

    return app


app = create_app()
