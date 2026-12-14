"""Live editing (iteration 7): an edit rebuilds and sends only the members it changes, and
cached member geometry survives a restart."""

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient
from keel_geometry import service
from keel_geometry.app import create_app
from keel_geometry.service import apply_operation, import_shell, member_cache_dir, structure
from keel_geometry.store import ShellStore
from keel_geometry.structure import generate as gen
from keel_schema import MemberKind, MemberOverride, OverrideMember


def _yacht(hulls_dir: Path, store: ShellStore) -> str:
    return import_shell((hulls_dir / "yacht20.step").read_bytes(), "yacht20.step", store).id


def test_edit_changes_only_the_edited_members_mesh(hulls_dir: Path, store: ShellStore) -> None:
    sid = _yacht(hulls_dir, store)
    before = {m.id: m.mesh_key for m in structure(sid, store).members}
    assert all(before.values())
    web = next(m for m in structure(sid, store).members if m.kind is MemberKind.WEB_FRAME)
    apply_operation(
        sid,
        OverrideMember(member_id=web.id, changes=MemberOverride(offset_mm=150)),
        store,
    )
    after = {m.id: m.mesh_key for m in structure(sid, store).members}
    changed = [i for i in after if before.get(i) != after[i]]
    assert changed == [web.id]


def test_member_geometry_survives_a_restart(hulls_dir: Path, store: ShellStore) -> None:
    sid = _yacht(hulls_dir, store)
    first = structure(sid, store)
    assert any(member_cache_dir(sid, store).glob("*.npz"))
    # A restart: empty memory caches and no stored structure.
    gen._cache.clear()
    (store.dir_for(sid) / "structure.json").unlink()
    service._SHAPES.clear()
    calls: list[int] = []
    original = gen.geometry.build

    def counting(solid, p):  # type: ignore[no-untyped-def]
        calls.append(1)
        return original(solid, p)

    gen.geometry.build = counting  # type: ignore[assignment]
    try:
        again = structure(sid, store)
    finally:
        gen.geometry.build = original  # type: ignore[assignment]
    assert calls == []
    assert [m.mesh_key for m in again.members] == [m.mesh_key for m in first.members]
    assert [m.volume_m3 for m in again.members] == [m.volume_m3 for m in first.members]


def test_meshes_endpoint_returns_only_requested_members(hulls_dir: Path, store: ShellStore) -> None:
    client = TestClient(create_app(store=store, demo_hull=Path("/nonexistent")))
    sid = _yacht(hulls_dir, store)
    members = client.get(f"/api/shells/{sid}/structure").json()["members"]
    keys = [m["mesh_key"] for m in members[:2]]
    one = client.post(f"/api/shells/{sid}/meshes", json={"keys": keys[:1]})
    two = client.post(f"/api/shells/{sid}/meshes", json={"keys": keys})
    assert one.status_code == 200
    assert one.headers["content-type"] == "model/gltf-binary"
    assert one.content[:4] == b"glTF"
    assert 0 < len(one.content) < len(two.content)


def test_member_edit_reuses_grid_lines(hulls_dir: Path, store: ShellStore) -> None:
    sid = _yacht(hulls_dir, store)
    first = service.grid_view(sid, store)
    web = next(m for m in structure(sid, store).members if m.kind is MemberKind.WEB_FRAME)
    view = apply_operation(
        sid, OverrideMember(member_id=web.id, changes=MemberOverride(offset_mm=100)), store
    )
    assert view.lines == first.lines
    assert view.compute_ms < first.compute_ms / 5


def test_structure_answers_202_with_progress_until_ready(
    hulls_dir: Path, store: ShellStore
) -> None:
    """ADR 028: a long generation never holds one request open; the client polls."""
    client = TestClient(
        create_app(store=store, demo_hull=Path("/nonexistent"), structure_wait_s=0.0)
    )
    sid = _yacht(hulls_dir, store)
    first = client.get(f"/api/shells/{sid}/structure")
    assert first.status_code == 202
    body = first.json()
    assert body["status"] == "generating"
    assert 0 <= body["done"] <= body["total"] or body["total"] == 0
    deadline = time.monotonic() + 300
    while True:
        res = client.get(f"/api/shells/{sid}/structure")
        if res.status_code == 200:
            break
        assert res.status_code == 202
        assert time.monotonic() < deadline
        time.sleep(0.2)
    assert res.json()["members"]


def test_concurrent_requests_generate_once(hulls_dir: Path, store: ShellStore) -> None:
    sid = _yacht(hulls_dir, store)
    calls: list[int] = []
    original = service.generate

    def counting(*a, **k):  # type: ignore[no-untyped-def]
        calls.append(1)
        return original(*a, **k)

    service.generate = counting  # type: ignore[assignment]
    try:
        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(lambda _: structure(sid, store), range(3)))
    finally:
        service.generate = original  # type: ignore[assignment]
    assert calls == [1]
    assert len({r.state_key for r in results}) == 1
