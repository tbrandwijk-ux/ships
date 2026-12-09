import { useGLTF } from '@react-three/drei';
import { useMemo } from 'react';
import * as THREE from 'three';

const hullMaterial = new THREE.MeshStandardMaterial({
  color: '#c9d3dc',
  metalness: 0.1,
  roughness: 0.6,
  side: THREE.DoubleSide,
});

/**
 * glTF from the service is in metres and Y-up. We rotate back to ship axes
 * (x forward, y to port, z up) so the scene matches the data model (ADR 004).
 */
export function HullModel({ url }: { url: string }) {
  const { scene } = useGLTF(url);
  const object = useMemo(() => {
    const clone = scene.clone(true);
    clone.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) (o as THREE.Mesh).material = hullMaterial;
    });
    return clone;
  }, [scene]);
  return (
    <group rotation={[Math.PI / 2, 0, 0]}>
      <primitive object={object} />
    </group>
  );
}
