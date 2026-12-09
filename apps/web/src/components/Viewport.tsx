import { Bounds, GizmoHelper, GizmoViewport, Grid, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Suspense } from 'react';
import * as THREE from 'three';
import { GridLines } from './GridLines';
import { HullModel } from './HullModel';
import { StructureModel } from './StructureModel';
import { Studio } from './Studio';
import type { GridLine } from '@keel/schema';

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

export function Viewport({
  meshUrl,
  gridLines,
  structureUrl,
  selected,
  onSelect,
  memberColors = null,
}: {
  meshUrl: string | null;
  gridLines: GridLine[] | null;
  structureUrl: string | null;
  selected: string | null;
  onSelect: (id: string | null) => void;
  memberColors?: Map<string, string> | null;
}) {
  return (
    <Canvas
      camera={{ position: [-60, -80, 50], fov: 35, near: 0.1, far: 5000, up: [0, 0, 1] }}
      gl={{ antialias: true, alpha: true }}
      dpr={[1, 2]}
      style={{ background: 'linear-gradient(#fbfcfd, #dfe5eb)' }}
    >
      <Studio />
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
            <HullModel url={meshUrl} visible={!structureUrl} />
          </Bounds>
        </Suspense>
      )}
      {structureUrl && (
        <Suspense fallback={null}>
          <StructureModel
            url={structureUrl}
            selected={selected}
            onSelect={onSelect}
            colors={memberColors}
          />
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
