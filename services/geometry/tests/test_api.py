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


def test_grid_and_operations(hulls_dir: Path, store: ShellStore) -> None:
    client = TestClient(create_app(store))
    with (hulls_dir / "wigley.step").open("rb") as fh:
        shell = client.post("/api/shells", files={"file": ("wigley.step", fh)}).json()
    view = client.get(f"/api/shells/{shell['id']}/grid").json()
    assert len(view["grid"]["frames"]["zones"]) == 3

    res = client.post(
        f"/api/shells/{shell['id']}/operations",
        json={"kind": "set_frame_spacing", "zone_id": "fore", "spacing_mm": 600},
    )
    assert res.status_code == 200, res.text
    assert res.json()["grid"]["frames"]["zones"][2]["frame_spacing_mm"] == 600

    bad = client.post(
        f"/api/shells/{shell['id']}/operations",
        json={"kind": "set_frame_spacing", "zone_id": "nope", "spacing_mm": 600},
    )
    assert bad.status_code == 422
    too_small = client.post(
        f"/api/shells/{shell['id']}/operations",
        json={"kind": "set_frame_spacing", "zone_id": "fore", "spacing_mm": 5},
    )
    assert too_small.status_code == 422
    assert (
        client.post(f"/api/shells/{shell['id']}/operations", json={"kind": "reset_grid"}).json()[
            "grid"
        ]["frames"]["zones"][2]["frame_spacing_mm"]
        == 650
    )

    ops = client.get(f"/api/shells/{shell['id']}/operations").json()
    assert [o["kind"] for o in ops] == ["set_frame_spacing", "reset_grid"]
