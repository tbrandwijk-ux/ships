import { Bounds, GizmoHelper, GizmoViewcube, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { Suspense, useMemo, type ReactNode } from 'react';
import * as THREE from 'three';
import { GridLines } from './GridLines';
import { HullModel } from './HullModel';
import type { MemberBox } from '../place';
import { StructureModel, type Axis } from './StructureModel';
import { Studio } from './Studio';
import type { GridLine, Member } from '@keel/schema';

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

/** View cube labels in drei's face order: +x, -x, +y, -y, +z, -z. */
const VIEW_FACES = ['Voor', 'Achter', 'BB', 'SB', 'Boven', 'Onder'];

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
  onMenu,
  onError,
  selectionBar = null,
  marked = null,
  dragLabel,
  onHoverPoint,
  onBoxes,
  overlay = null,
}: {
  meshUrl: string | null;
  gridLines: GridLine[] | null;
  /** The structure to show, or null for the bare hull. */
  structure: { shellId: string; members: Member[] } | null;
  selected: string | null;
  onSelect: (id: string | null, mode?: 'add' | 'ring') => void;
  memberColors?: Map<string, string> | null;
  /** Section view: keep everything aft of x = sectionMm. */
  sectionMm?: number | null;
  moveAxis?: Axis | null;
  onMove?: (deltaMm: number) => void;
  fitSignal?: number;
  /** Place tool: a click in the model reports the point (ship axes, mm) instead of selecting. */
  onPick?: (point: { x: number; y: number; z: number }, memberIds: string[]) => void;
  onMenu?: (id: string, clientX: number, clientY: number) => void;
  onError?: (message: string) => void;
  /** Context bar for the selected member, drawn next to it in the model (ADR 027). */
  selectionBar?: ReactNode;
  marked?: ReadonlySet<string> | null;
  dragLabel?: (deltaMm: number) => string;
  onHoverPoint?: (point: { x: number; y: number; z: number } | null) => void;
  onBoxes?: (boxes: Map<string, MemberBox>) => void;
  /** Extra 3D content in ship axes (metres), e.g. the click-to-add ghost (ADR 034). */
  overlay?: ReactNode;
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
              onHoverPoint={structure ? undefined : onHoverPoint}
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
            onMenu={onMenu}
            bar={selectionBar}
            marked={marked}
            dragLabel={dragLabel}
            onHoverPoint={onHoverPoint}
            onBoxes={onBoxes}
          />
        </Suspense>
      )}
      {gridLines && <GridLines lines={gridLines} />}
      {overlay}
      <OrbitControls makeDefault />
      {/* View cube (ADR 018): click a face, edge or corner for that view. Faces in ship
          terms: +x fore, -x aft, +y port (BB), -y starboard (SB), +z top, -z bottom. */}
      <GizmoHelper alignment="top-right" margin={[70, 70]}>
        <GizmoViewcube
          faces={VIEW_FACES}
          color="#f7f9fb"
          hoverColor="#cfe0f1"
          textColor="#3a4855"
          strokeColor="#9aa5b1"
          opacity={0.95}
          font="20px system-ui, sans-serif"
        />
      </GizmoHelper>
    </Canvas>
  );
}
