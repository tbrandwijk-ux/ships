import base64
from pathlib import Path

from fastapi.testclient import TestClient
from keel_geometry.app import create_app
from keel_geometry.store import ShellStore


def _auth(password: str, user: str = "demo") -> dict[str, str]:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_serves_web_client_with_spa_fallback(tmp_path: Path, store: ShellStore) -> None:
    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<html>keel</html>")
    (web / "assets" / "app.js").write_text("console.log(1)")
    client = TestClient(create_app(store, web_dir=web))

    assert client.get("/").text == "<html>keel</html>"
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/some/client/route").text == "<html>keel</html>"
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/shells/nope").status_code == 404
    assert client.get("/api/unknown").status_code == 404


def test_demo_password(store: ShellStore) -> None:
    client = TestClient(create_app(store, demo_password="sloep"))

    assert client.get("/api/health").status_code == 200
    res = client.get("/api/shells/nope")
    assert res.status_code == 401
    assert res.headers["www-authenticate"].startswith("Basic")
    assert client.get("/api/shells/nope", headers=_auth("wrong")).status_code == 401
    assert client.get("/api/shells/nope", headers={"Authorization": "Basic !!"}).status_code == 401
    assert client.get("/api/shells/nope", headers=_auth("sloep")).status_code == 404


def test_demo_hull_is_imported_once(hulls_dir: Path, store: ShellStore) -> None:
    client = TestClient(create_app(store, demo_hull=hulls_dir / "superyacht.step"))
    first = client.get("/api/demo")
    assert first.status_code == 200, first.text
    assert first.json()["filename"] == "superyacht.step"
    assert client.get("/api/demo").json()["id"] == first.json()["id"]
    # A new app on the same store (a restart) reuses the imported shell.
    again = TestClient(create_app(store, demo_hull=hulls_dir / "superyacht.step"))
    assert again.get("/api/demo").json()["id"] == first.json()["id"]
    assert client.get(first.json()["mesh_url"]).status_code == 200


def test_no_demo_hull(tmp_path: Path, store: ShellStore) -> None:
    client = TestClient(create_app(store, demo_hull=tmp_path / "missing.step"))
    assert client.get("/api/demo").status_code == 404


def test_changed_demo_hull_is_imported_again(
    tmp_path: Path, hulls_dir: Path, store: ShellStore
) -> None:
    hull = tmp_path / "demo.step"
    hull.write_bytes((hulls_dir / "wigley.step").read_bytes())
    first = TestClient(create_app(store, demo_hull=hull)).get("/api/demo").json()
    hull.write_bytes((hulls_dir / "superyacht.step").read_bytes())
    second = TestClient(create_app(store, demo_hull=hull)).get("/api/demo").json()
    assert second["id"] != first["id"]
    assert second["stats"]["solid_count"] == 3
