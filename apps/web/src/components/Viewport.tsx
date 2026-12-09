import { Bounds, GizmoHelper, GizmoViewport, Grid, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Suspense } from 'react';
import * as THREE from 'three';
import { GridLines } from './GridLines';
import { HullModel } from './HullModel';
import type { GridLine } from '@keel/schema';

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

export function Viewport({
  meshUrl,
  gridLines,
}: {
  meshUrl: string | null;
  gridLines: GridLine[] | null;
}) {
  return (
    <Canvas camera={{ position: [-60, -80, 50], fov: 35, near: 0.1, far: 5000, up: [0, 0, 1] }}>
      <color attach="background" args={['#f4f6f8']} />
      <hemisphereLight args={['#ffffff', '#8a96a3', 1.2]} />
      <directionalLight position={[50, -80, 100]} intensity={1.5} />
      <Grid
        rotation={[Math.PI / 2, 0, 0]}
        infiniteGrid
        cellSize={1}
        sectionSize={10}
        cellColor="#dde3e8"
        sectionColor="#bcc6cf"
        fadeDistance={600}
      />
      {meshUrl && (
        <Suspense fallback={null}>
          <Bounds key={meshUrl} fit clip observe margin={1.2}>
            <HullModel url={meshUrl} />
          </Bounds>
        </Suspense>
      )}
      {gridLines && <GridLines lines={gridLines} />}
      <OrbitControls makeDefault />
      <GizmoHelper alignment="bottom-right" margin={[64, 64]}>
        <GizmoViewport labelColor="white" />
      </GizmoHelper>
    </Canvas>
  );
}
