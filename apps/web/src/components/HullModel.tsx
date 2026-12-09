import { useBounds, useGLTF } from '@react-three/drei';
import { useEffect, useMemo } from 'react';
import * as THREE from 'three';

const hullMaterial = new THREE.MeshStandardMaterial({
  color: '#c9d3dc',
  metalness: 0.1,
  roughness: 0.6,
  side: THREE.DoubleSide,
  // Push the surface back a little so grid lines on it don't z-fight.
  polygonOffset: true,
  polygonOffsetFactor: 1,
  polygonOffsetUnits: 1,
});

/**
 * glTF from the service is in metres and Y-up. We rotate back to ship axes
 * (x forward, y to port, z up) so the scene matches the data model (ADR 004).
 */
export function HullModel({ url, visible = true }: { url: string; visible?: boolean }) {
  const { scene } = useGLTF(url);
  const object = useMemo(() => {
    const clone = scene.clone(true);
    clone.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) (o as THREE.Mesh).material = hullMaterial;
    });
    return clone;
  }, [scene]);
  const bounds = useBounds();
  useEffect(() => {
    // Fit the camera once the model has loaded (Bounds alone fits before Suspense resolves).
    bounds.refresh().clip().fit();
  }, [bounds, object]);
  return (
    <group rotation={[Math.PI / 2, 0, 0]} visible={visible}>
      <primitive object={object} />
    </group>
  );
}
