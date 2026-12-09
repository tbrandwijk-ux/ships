import { useThree } from '@react-three/fiber';
import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

/**
 * CAD-style lighting: a soft studio environment map (generated locally, no HDR download) for
 * reflections and fill, plus a key light. Metal members pick up highlights from it.
 */
export function Studio() {
  const gl = useThree((s) => s.gl);
  const env = useMemo(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const room = new RoomEnvironment();
    const texture = pmrem.fromScene(room, 0.04).texture;
    room.dispose();
    pmrem.dispose();
    return texture;
  }, [gl]);
  useEffect(() => () => env.dispose(), [env]);
  return (
    <>
      <primitive object={env} attach="environment" />
      <hemisphereLight args={['#ffffff', '#9aa5b1', 0.5]} />
      <directionalLight position={[60, -90, 120]} intensity={1.6} />
      <directionalLight position={[-80, 60, 40]} intensity={0.4} />
    </>
  );
}

/** Dark feature lines (creases above the angle, and open borders) on top of a mesh. */
export function addEdges(mesh: THREE.Mesh, color: string, opacity: number, angleDeg = 25) {
  const lines = new THREE.LineSegments(
    new THREE.EdgesGeometry(mesh.geometry, angleDeg),
    new THREE.LineBasicMaterial({ color, transparent: opacity < 1, opacity }),
  );
  lines.raycast = () => {}; // never pick edges; clicks go to the surfaces
  lines.userData.edges = true;
  mesh.add(lines);
  return lines;
}
