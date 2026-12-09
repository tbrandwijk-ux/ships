import { useBounds, useGLTF } from '@react-three/drei';
import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { addEdges } from './Studio';

const hullMaterial = new THREE.MeshStandardMaterial({
  color: '#c3ccd6',
  metalness: 0.3,
  roughness: 0.45,
  envMapIntensity: 0.7,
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
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh && !mesh.userData.edges) {
        mesh.material = hullMaterial;
        addEdges(mesh, '#3b4652', 0.55);
      }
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
