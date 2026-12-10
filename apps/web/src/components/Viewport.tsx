import { Bounds, GizmoHelper, GizmoViewport, Grid, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Suspense, useMemo } from 'react';
import * as THREE from 'three';
import { GridLines } from './GridLines';
import { HullModel } from './HullModel';
import { StructureModel, type Axis } from './StructureModel';
import { Studio } from './Studio';
import type { GridLine, Member } from '@keel/schema';

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

export function Viewport({
  meshUrl,
  gridLines,
  structure,
  selected,
  onSelect,
  memberColors = null,
  sectionMm = null,
  moveAxis = null,
  onMove,
  fitSignal = 0,
  onPick,
  onError,
}: {
  meshUrl: string | null;
  gridLines: GridLine[] | null;
  /** The structure to show, or null for the bare hull. */
  structure: { shellId: string; members: Member[] } | null;
  selected: string | null;
  onSelect: (id: string | null) => void;
  memberColors?: Map<string, string> | null;
  /** Section view: keep everything aft of x = sectionMm. */
  sectionMm?: number | null;
  moveAxis?: Axis | null;
  onMove?: (deltaMm: number) => void;
  fitSignal?: number;
  /** Place tool: a click in the model reports the point (ship axes, mm) instead of selecting. */
  onPick?: (point: { x: number; y: number; z: number }, memberIds: string[]) => void;
  onError?: (message: string) => void;
}) {
  const clip = useMemo(
    () =>
      sectionMm == null ? null : new THREE.Plane(new THREE.Vector3(-1, 0, 0), sectionMm / 1000),
    [sectionMm],
  );
  return (
    <Canvas
      camera={{ position: [-60, -80, 50], fov: 35, near: 0.1, far: 5000, up: [0, 0, 1] }}
      gl={{ antialias: true, alpha: true }}
      dpr={[1, 2]}
      onCreated={({ gl }) => {
        gl.localClippingEnabled = true;
      }}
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
            <HullModel
              url={meshUrl}
              visible={!structure}
              clip={clip}
              fitSignal={fitSignal}
              sectionMm={sectionMm}
              onPick={structure ? undefined : onPick}
            />
          </Bounds>
        </Suspense>
      )}
      {structure && (
        <Suspense fallback={null}>
          <StructureModel
            shellId={structure.shellId}
            members={structure.members}
            onError={onError}
            selected={selected}
            onSelect={onSelect}
            colors={memberColors}
            clip={clip}
            moveAxis={moveAxis}
            onMove={onMove}
            onPick={onPick}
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
