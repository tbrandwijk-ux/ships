"""Live editing (iteration 7): an edit rebuilds and sends only the members it changes, and
cached member geometry survives a restart."""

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
