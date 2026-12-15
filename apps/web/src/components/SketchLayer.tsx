import { Html } from '@react-three/drei';
import { useThree, type ThreeEvent } from '@react-three/fiber';
import { useEffect, useMemo, useState } from 'react';
import * as THREE from 'three';
import { fromPlane, toPlane, type SketchShape } from '../workbench';

type UV = { u: number; v: number };

/**
 * Sketch on a plane (ADR 042): a see-through drawing plane at a member's plane; drag to draw
 * a rectangle or circle. Orbiting is off while sketching; the finished shape is reported in
 * plane coordinates (mm). Ship axes, metres.
 */
export function SketchLayer({
  axis,
  position,
  shape,
  size = 100000,
  onSketch,
}: {
  axis: 'x' | 'y' | 'z';
  /** Plane position, mm. */
  position: number;
  shape: SketchShape;
  /** Drawing plane size, mm. */
  size?: number;
  onSketch: (a: UV, b: UV) => void;
}) {
  const get = useThree((s) => s.get);
  useEffect(() => {
    const controls = get().controls as { enabled: boolean } | null;
    if (!controls) return;
    controls.enabled = false;
    return () => {
      controls.enabled = true;
    };
  }, [get]);
  const [a, setA] = useState<UV | null>(null);
  const [b, setB] = useState<UV | null>(null);
  const snap = (n: number) => Math.round(n / 10) * 10;
  const uvOf = (e: ThreeEvent<PointerEvent>): UV => {
    const p = toPlane(axis, { x: e.point.x * 1000, y: e.point.y * 1000, z: e.point.z * 1000 });
    return { u: snap(p.u), v: snap(p.v) };
  };
  const rotation: [number, number, number] =
    axis === 'x' ? [0, Math.PI / 2, 0] : axis === 'y' ? [Math.PI / 2, 0, 0] : [0, 0, 0];
  const centre = fromPlane(axis, position, 0, 0);
  const outline = useMemo(() => {
    if (!a || !b) return null;
    const pts: UV[] = [];
    if (shape === 'circle') {
      const r = Math.max(Math.abs(b.u - a.u), Math.abs(b.v - a.v));
      for (let i = 0; i <= 64; i++) {
        const t = (i / 64) * Math.PI * 2;
        pts.push({ u: a.u + r * Math.cos(t), v: a.v + r * Math.sin(t) });
      }
    } else {
      pts.push(a, { u: b.u, v: a.v }, b, { u: a.u, v: b.v }, a);
    }
    const g = new THREE.BufferGeometry().setFromPoints(
      pts.map((p) => {
        const w = fromPlane(axis, position, p.u, p.v);
        return new THREE.Vector3(w.x / 1000, w.y / 1000, w.z / 1000);
      }),
    );
    return g;
  }, [a, b, shape, axis, position]);
  useEffect(() => () => outline?.dispose(), [outline]);
  const label =
    a && b
      ? shape === 'circle'
        ? `Ø ${2 * Math.max(Math.abs(b.u - a.u), Math.abs(b.v - a.v))}`
        : `${Math.abs(b.u - a.u)} × ${Math.abs(b.v - a.v)}`
      : null;
  const labelAt = a && b ? fromPlane(axis, position, b.u, b.v) : null;
  return (
    <group>
      <mesh
        position={[centre.x / 1000, centre.y / 1000, centre.z / 1000]}
        rotation={rotation}
        onPointerDown={(e) => {
          if (e.button !== 0) return;
          e.stopPropagation();
          const p = uvOf(e);
          setA(p);
          setB(p);
        }}
        onPointerMove={(e) => {
          if (!a) return;
          e.stopPropagation();
          setB(uvOf(e));
        }}
        onPointerUp={(e) => {
          if (!a || !b) return;
          e.stopPropagation();
          onSketch(a, uvOf(e));
          setA(null);
          setB(null);
        }}
      >
        <planeGeometry args={[size / 1000, size / 1000]} />
        <meshBasicMaterial
          color="#5b9bff"
          transparent
          opacity={0.07}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>
      {outline && (
        <lineLoop geometry={outline} renderOrder={20}>
          <lineBasicMaterial color="#5b9bff" depthTest={false} />
        </lineLoop>
      )}
      {label && labelAt && (
        <Html
          position={[labelAt.x / 1000, labelAt.y / 1000, labelAt.z / 1000]}
          style={{ pointerEvents: 'none' }}
        >
          <span className="k-sketch-label">{label}</span>
        </Html>
      )}
    </group>
  );
}
