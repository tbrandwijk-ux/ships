from pathlib import Path

from fastapi.testclient import TestClient
from keel_geometry.app import create_app
from keel_geometry.store import ShellStore


def test_upload_and_fetch(hulls_dir: Path, store: ShellStore) -> None:
    client = TestClient(create_app(store))
    assert client.get("/api/health").json()["status"] == "ok"

    with (hulls_dir / "wigley.step").open("rb") as fh:
        res = client.post("/api/shells", files={"file": ("wigley.step", fh)})
    assert res.status_code == 201, res.text
    shell = res.json()

    assert client.get(f"/api/shells/{shell['id']}").json() == shell
    mesh = client.get(shell["mesh_url"])
    assert mesh.status_code == 200
    assert mesh.headers["content-type"] == "model/gltf-binary"
    assert mesh.content[:4] == b"glTF"


def test_rejects_unknown_format(store: ShellStore) -> None:
    client = TestClient(create_app(store))
    res = client.post("/api/shells", files={"file": ("hull.3dm", b"xx")})
    assert res.status_code == 415


def test_rejects_garbage_step(store: ShellStore) -> None:
    client = TestClient(create_app(store))
    res = client.post("/api/shells", files={"file": ("hull.step", b"not a step file")})
    assert res.status_code == 422


def test_unknown_shell_is_404(store: ShellStore) -> None:
    client = TestClient(create_app(store))
    assert client.get("/api/shells/doesnotexist").status_code == 404
    assert client.get("/api/shells/../etc/mesh.glb").status_code == 404
