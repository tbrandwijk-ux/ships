import * as THREE from 'three';

/**
 * Section view (ADR 045): the slab around the viewed frame and the outline where the front
 * clip plane cuts the members.
 */

/** Half depth of the section slab (mm): the viewed frame plus a short stub of what it meets. */
export const SECTION_HALF_SLAB_MM = 75;

/** Front and back of the slab around a frame at ``frameMm`` (both mm). */
export function sectionSlab(frameMm: number | null): { front: number; depth: number } | null {
  if (frameMm == null) return null;
  return { front: frameMm + SECTION_HALF_SLAB_MM, depth: 2 * SECTION_HALF_SLAB_MM };
}

const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const _box = new THREE.Box3();

/**
 * Line segments (world coordinates) where ``plane`` cuts the meshes under ``root``: the cut
 * outline of every member, drawn on top of the section caps so plate thickness and profile
 * shapes read like a drawing. Meshes flagged as caps or edges are skipped; meshes whose box
 * lies on one side of the plane cost one box test.
 */
export function sectionOutline(root: THREE.Object3D, plane: THREE.Plane): Float32Array {
  root.updateMatrixWorld(true);
  const out: number[] = [];
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh || !mesh.visible || mesh.userData.cap || mesh.userData.edges) return;
    const geo = mesh.geometry;
    if (!geo.boundingBox) geo.computeBoundingBox();
    _box.copy(geo.boundingBox!).applyMatrix4(mesh.matrixWorld);
    if (!plane.intersectsBox(_box)) return;
    const pos = geo.getAttribute('position');
    const index = geo.getIndex();
    const n = index ? index.count : pos.count;
    const m = mesh.matrixWorld;
    const at = (i: number) => (index ? index.getX(i) : i);
    for (let i = 0; i + 2 < n; i += 3) {
      _a.fromBufferAttribute(pos, at(i)).applyMatrix4(m);
      _b.fromBufferAttribute(pos, at(i + 1)).applyMatrix4(m);
      _c.fromBufferAttribute(pos, at(i + 2)).applyMatrix4(m);
      cutTriangle(_a, _b, _c, plane, out);
    }
  });
  return new Float32Array(out);
}

/** Append the segment where the plane crosses triangle abc, if it does. */
function cutTriangle(
  a: THREE.Vector3,
  b: THREE.Vector3,
  c: THREE.Vector3,
  plane: THREE.Plane,
  out: number[],
) {
  const da = plane.distanceToPoint(a);
  const db = plane.distanceToPoint(b);
  const dc = plane.distanceToPoint(c);
  const pts: number[] = [];
  const edge = (p: THREE.Vector3, q: THREE.Vector3, dp: number, dq: number) => {
    if ((dp > 0 && dq <= 0) || (dp <= 0 && dq > 0)) {
      const t = dp / (dp - dq);
      pts.push(p.x + (q.x - p.x) * t, p.y + (q.y - p.y) * t, p.z + (q.z - p.z) * t);
    }
  };
  edge(a, b, da, db);
  edge(b, c, db, dc);
  edge(c, a, dc, da);
  if (pts.length === 6) out.push(...pts);
}
