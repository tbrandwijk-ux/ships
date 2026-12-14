import { useBounds, useGLTF } from '@react-three/drei';
import type { ThreeEvent } from '@react-three/fiber';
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
export function HullModel({
  url,
  visible = true,
  clip = null,
  fitSignal = 0,
  sectionMm = null,
  onPick,
  onHoverPoint,
}: {
  url: string;
  visible?: boolean;
  clip?: THREE.Plane | null;
  /** Bump to fit the camera again (e.g. after the layout changed). */
  fitSignal?: number;
  /** With a section: look at the cut from fore, slightly from above and to port. */
  sectionMm?: number | null;
  onPick?: (point: { x: number; y: number; z: number }, memberIds: string[]) => void;
  /** Click-to-add (ADR 034): the hull point under the cursor, ship axes in mm. */
  onHoverPoint?: (point: { x: number; y: number; z: number } | null) => void;
}) {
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
  useEffect(() => {
    object.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (mesh.isMesh || (o as THREE.LineSegments).isLineSegments)
        (mesh.material as THREE.Material).clippingPlanes = clip ? [clip] : null;
    });
  }, [object, clip]);
  const bounds = useBounds();
  useEffect(() => {
    // Fit the camera once the model has loaded (Bounds alone fits before Suspense resolves).
    const b = bounds.refresh().clip();
    if (sectionMm == null) {
      b.fit();
      return;
    }
    const { center, distance } = b.getSize();
    const x = sectionMm / 1000;
    b.moveTo([x + distance * 0.38, center.y + distance * 0.16, center.z + distance * 0.1]).lookAt({
      target: [x, center.y, center.z],
    });
    // Only on toggling the section, not while sliding it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bounds, object, fitSignal, sectionMm == null]);
  return (
    <group rotation={[Math.PI / 2, 0, 0]} visible={visible}>
      <primitive
        object={object}
        onClick={
          onPick
            ? (e: ThreeEvent<MouseEvent>) => {
                e.stopPropagation();
                onPick({ x: e.point.x * 1000, y: e.point.y * 1000, z: e.point.z * 1000 }, []);
              }
            : undefined
        }
        onPointerMove={
          onHoverPoint
            ? (e: ThreeEvent<PointerEvent>) => {
                if (e.buttons !== 0) return;
                onHoverPoint({ x: e.point.x * 1000, y: e.point.y * 1000, z: e.point.z * 1000 });
              }
            : undefined
        }
        onPointerOut={onHoverPoint ? () => onHoverPoint(null) : undefined}
      />
    </group>
  );
}
