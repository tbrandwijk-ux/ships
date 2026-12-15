"""FastAPI app for the geometry service."""

from __future__ import annotations

import base64
import binascii
import logging
import os
import secrets
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from keel_schema import (
    SCHEMA_VERSION,
    AgentReply,
    AgentRequest,
    AgentStatus,
    GridView,
    Operation,
    Production,
    Profile,
    Rollback,
    Shell,
    Structure,
    StructureProgress,
    VesselOperation,
)
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import Scope

from keel_geometry.agent import LlmConfig, LlmUnavailableError, config_from_env, run_agent
from keel_geometry.agent.loop import ClientFactory as _ClientFactory
from keel_geometry.demo import default_demo_hull, demo_shell, seed
from keel_geometry.grid import GridError
from keel_geometry.service import (
    apply_operation,
    ensure_meshes,
    grid_view,
    import_shell,
    member_meshes,
    operations,
    production,
    redo,
    rollback,
    structure_or_progress,
    undo,
    warm_up,
)
from keel_geometry.shell_io import ImportFailedError, UnsupportedFormatError
from keel_geometry.store import ShellStore
from keel_geometry.structure import profiles
from keel_geometry.structure.edits import EditError

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 200 * 1024 * 1024


def _ocp_version() -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return version("cadquery-ocp-novtk")
    except PackageNotFoundError:
        return "unknown"


class SpaStaticFiles(StaticFiles):
    """Static files with a fallback to index.html for client-side routes (not for /api)."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or path.startswith("api"):
                raise
            return await super().get_response("index.html", scope)


class MeshRequest(BaseModel):
    keys: list[str] = Field(max_length=200_000)


def _password_ok(header: str | None, password: str) -> bool:
    """Check an HTTP Basic Authorization header. Any user name is accepted."""
    if not header or not header.lower().startswith("basic "):
        return False
    try:
        decoded = base64.b64decode(header[6:].strip(), validate=True).decode()
    except (binascii.Error, UnicodeDecodeError):
        return False
    _, _, given = decoded.partition(":")
    return secrets.compare_digest(given.encode(), password.encode())


def create_app(
    store: ShellStore | None = None,
    web_dir: Path | None = None,
    demo_password: str | None = None,
    demo_hull: Path | None = None,
    llm: LlmConfig | None = None,
    llm_client_factory: _ClientFactory | None = None,
    structure_wait_s: float = 20.0,
    warm: bool | None = None,
) -> FastAPI:
    """Build the app.

    ``web_dir`` (env ``KEEL_WEB_DIR``) also serves the built web client from this process,
    used by the single-container demo deployment (ADR 005). ``demo_password``
    (env ``KEEL_DEMO_PASSWORD``) puts everything except /api/health behind HTTP Basic auth.
    ``demo_hull`` (env ``KEEL_DEMO_HULL``, default the repo's superyacht test hull) is served by
    /api/demo so the client can show a model on start. ``llm`` (env ``KEEL_LLM_*``, see
    ``keel_geometry.agent.llm``) configures the design agent; without it the agent endpoint
    answers 503. ``structure_wait_s`` is how long GET .../structure waits before answering
    202 with progress (ADR 028). ``warm`` (env ``KEEL_WARMUP=1``) generates the demo structure
    in the background on start, so the first visitor after a deploy does not wait for it.
    ``KEEL_DEMO_SEED`` names a directory with the demo prebuilt at image build time, copied
    into the store on start (ADR 029).
    """
    app = FastAPI(title="Keel geometry service", version="0.2.0")
    # Grid views carry a few hundred kB of polylines; they compress ~5x.
    app.add_middleware(GZipMiddleware, minimum_size=2048)
    shell_store = store or ShellStore()
    if web_dir is None and os.environ.get("KEEL_WEB_DIR"):
        web_dir = Path(os.environ["KEEL_WEB_DIR"])
    if demo_hull is None:
        demo_hull = default_demo_hull()
    llm_config = llm if llm is not None else config_from_env()
    if demo_password is None:
        demo_password = os.environ.get("KEEL_DEMO_PASSWORD") or None
    if warm is None:
        warm = os.environ.get("KEEL_WARMUP") == "1"
    seed_dir = os.environ.get("KEEL_DEMO_SEED")
    if seed_dir:
        seed(shell_store, Path(seed_dir))
    if warm and demo_hull is not None and demo_hull.exists():
        warm_up(shell_store, demo_hull)

    if demo_password:
        password = demo_password

        @app.middleware("http")
        async def basic_auth(
            request: Request, call_next: Callable[[Request], Awaitable[Response]]
        ) -> Response:
            if request.url.path == "/api/health" or _password_ok(
                request.headers.get("authorization"), password
            ):
                return await call_next(request)
            return PlainTextResponse(
                "Keel demo: password required.",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Keel demo"'},
            )

    def _require_shell(shell_id: str) -> None:
        try:
            shell_store.get(shell_id)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc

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

    @app.get("/api/demo")
    def get_demo() -> Shell:
        if demo_hull is None or not demo_hull.exists():
            raise HTTPException(404, "No demo hull configured.")
        return ensure_meshes(demo_shell(shell_store, demo_hull).id, shell_store)

    @app.get("/api/shells/{shell_id}")
    def get_shell(shell_id: str) -> Shell:
        try:
            return ensure_meshes(shell_id, shell_store)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc

    @app.get("/api/shells/{shell_id}/mesh.glb")
    def get_mesh(shell_id: str) -> FileResponse:
        try:
            ensure_meshes(shell_id, shell_store)
            path = shell_store.mesh_path(shell_id)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc
        if not path.exists():
            raise HTTPException(404, "Shell not found.")
        return FileResponse(path, media_type="model/gltf-binary")

    @app.get("/api/shells/{shell_id}/grid")
    def get_grid(shell_id: str) -> GridView:
        try:
            return grid_view(shell_id, shell_store)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc

    @app.post("/api/shells/{shell_id}/operations")
    def post_operation(shell_id: str, op: Annotated[VesselOperation, Body()]) -> GridView:
        _require_shell(shell_id)
        try:
            return apply_operation(shell_id, op, shell_store)
        except (GridError, EditError) as exc:
            raise HTTPException(422, str(exc)) from exc
        except KeyError as exc:  # e.g. an unknown profile designation
            raise HTTPException(422, str(exc.args[0]) if exc.args else "Unknown key.") from exc

    @app.get("/api/profiles")
    def list_profiles() -> list[Profile]:
        return list(profiles.CATALOGUE.values())

    @app.post("/api/shells/{shell_id}/undo")
    def post_undo(shell_id: str) -> GridView:
        _require_shell(shell_id)
        return undo(shell_id, shell_store)

    @app.post("/api/shells/{shell_id}/redo")
    def post_redo(shell_id: str) -> GridView:
        _require_shell(shell_id)
        return redo(shell_id, shell_store)

    @app.post("/api/shells/{shell_id}/rollback")
    def post_rollback(shell_id: str, body: Annotated[Rollback, Body()]) -> GridView:
        _require_shell(shell_id)
        try:
            return rollback(shell_id, shell_store, body.seq)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get(
        "/api/shells/{shell_id}/structure",
        response_model=Structure,
        responses={202: {"model": StructureProgress, "description": "Still generating."}},
    )
    def get_structure(shell_id: str) -> Structure | JSONResponse:
        """The structure, or 202 with progress while it is generated (ADR 028): poll again."""
        try:
            result = structure_or_progress(shell_id, shell_store, wait_s=structure_wait_s)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc
        if isinstance(result, StructureProgress):
            return JSONResponse(result.model_dump(mode="json"), status_code=202)
        return result

    @app.get("/api/shells/{shell_id}/production", response_model=Production)
    def get_production(shell_id: str) -> Production:
        """Plate splitting and block division (ADR 041)."""
        _require_shell(shell_id)
        try:
            return production(shell_id, shell_store)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/agent")
    def agent_status() -> AgentStatus:
        if not llm_config.available:
            return AgentStatus(available=False, reason="Geen taalmodel geconfigureerd.")
        first = llm_config.providers[0]
        return AgentStatus(
            available=True, provider=first.name, model=first.model, region=first.region
        )

    @app.post("/api/shells/{shell_id}/agent")
    def post_agent(shell_id: str, request: AgentRequest) -> AgentReply:
        _require_shell(shell_id)
        kwargs = {"client_factory": llm_client_factory} if llm_client_factory else {}
        try:
            return run_agent(
                shell_id,
                request.prompt,
                shell_store,
                llm_config,
                selection=request.selection,
                **kwargs,
            )
        except LlmUnavailableError as exc:
            raise HTTPException(503, str(exc)) from exc
        except Exception as exc:
            if type(exc).__module__.startswith("anthropic"):
                log.exception("agent call failed")
                raise HTTPException(502, "The language model cannot be reached.") from exc
            raise

    @app.get("/api/shells/{shell_id}/structure.glb")
    def get_structure_mesh(shell_id: str) -> FileResponse:
        try:
            path = shell_store.members_mesh_path(shell_id)
        except KeyError as exc:
            raise HTTPException(404, "Shell not found.") from exc
        if not path.exists():
            raise HTTPException(404, "No structure generated yet.")
        return FileResponse(path, media_type="model/gltf-binary")

    @app.post("/api/shells/{shell_id}/meshes")
    def post_meshes(shell_id: str, request: MeshRequest) -> Response:
        """Meshes of the current structure's members by mesh key (one glTF). The client asks
        only for the keys it has not loaded yet, so an edit transfers the changed members."""
        _require_shell(shell_id)
        return Response(
            member_meshes(shell_id, request.keys, shell_store), media_type="model/gltf-binary"
        )

    @app.get("/api/shells/{shell_id}/operations")
    def list_operations(shell_id: str) -> list[Operation]:
        _require_shell(shell_id)
        return operations(shell_id, shell_store)

    if web_dir is not None:
        # Mounted last so the API routes above take precedence.
        app.mount("/", SpaStaticFiles(directory=web_dir, html=True), name="web")

    return app


app = create_app()
