import type { ThreeEvent } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { addEdges } from './Studio';

const HIGHLIGHT = new THREE.Color('#ff3d71');
const UNCHECKED = '#b8c0c8';

/**
 * Generated members, one glTF node per member (member id in the node's extras). glTF is Y-up, so
 * rotate back to ship axes like the hull. Clicking a member reports its id.
 */
export function StructureModel({
  url,
  selected,
  onSelect,
  colors = null,
}: {
  url: string;
  selected: string | null;
  onSelect: (id: string | null) => void;
  /** Colour per member id (e.g. rule-check status); members not in the map are grey. */
  colors?: Map<string, string> | null;
}) {
  const { scene } = useGLTF(url);
  const object = useMemo(() => {
    const clone = scene.clone(true);
    const meshes: THREE.Mesh[] = [];
    clone.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh);
    });
    for (const mesh of meshes) {
      // Own material per mesh so highlighting one member does not colour the rest.
      mesh.material = (mesh.material as THREE.Material).clone();
      const m = mesh.material as THREE.MeshStandardMaterial;
      m.userData.baseColor = m.color.clone();
      m.envMapIntensity = 0.6;
      // Push faces back a little so their edge lines draw cleanly on top.
      m.polygonOffset = true;
      m.polygonOffsetFactor = 1;
      m.polygonOffsetUnits = 1;
      if (m.transparent) m.depthWrite = false;
      addEdges(mesh, '#1f2a36', m.transparent ? 0.25 : 0.7);
    }
    return clone;
  }, [scene]);

  useEffect(() => {
    object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const m = mesh.material as THREE.MeshStandardMaterial;
      const id = memberId(mesh);
      if (id !== null && id === selected) m.color.copy(HIGHLIGHT);
      else if (colors) m.color.set((id !== null && colors.get(id)) || UNCHECKED);
      else m.color.copy(m.userData.baseColor as THREE.Color);
    });
  }, [object, selected, colors]);

  function onClick(e: ThreeEvent<MouseEvent>) {
    e.stopPropagation();
    // Plates are see-through: prefer the first opaque member under the cursor.
    const hit =
      e.intersections.find(
        (i) => !((i.object as THREE.Mesh).material as THREE.Material).transparent,
      ) ?? e.intersections[0];
    onSelect(hit ? memberId(hit.object) : null);
  }

  return (
    <group rotation={[Math.PI / 2, 0, 0]}>
      <primitive object={object} onClick={onClick} onPointerMissed={() => onSelect(null)} />
    </group>
  );
}

/**
 * The member id travels in the node's glTF extras (three puts them in userData). Node names
 * can't be used: three strips ':' from them.
 */
function memberId(o: THREE.Object3D): string | null {
  let cur: THREE.Object3D | null = o;
  while (cur) {
    const id = (cur.userData as { id?: unknown }).id;
    if (typeof id === 'string') return id;
    cur = cur.parent;
  }
  return null;
}
