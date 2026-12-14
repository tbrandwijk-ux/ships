import { useEffect, useMemo } from 'react';
import * as THREE from 'three';

/** Polylines (flat x,y,z lists in mm) as one line object in ship axes (metres). */
function useLines(lines: number[][], color: string, width: number) {
  const object = useMemo(() => {
    const segs: number[] = [];
    for (const l of lines)
      for (let i = 0; i + 5 < l.length; i += 3)
        segs.push(
          l[i]! / 1000,
          l[i + 1]! / 1000,
          l[i + 2]! / 1000,
          l[i + 3]! / 1000,
          l[i + 4]! / 1000,
          l[i + 5]! / 1000,
        );
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(segs, 3));
    const mat = new THREE.LineBasicMaterial({
      color,
      linewidth: width,
      depthTest: false,
      transparent: true,
      opacity: 0.9,
    });
    const o = new THREE.LineSegments(g, mat);
    o.renderOrder = 20;
    o.raycast = () => {};
    return o;
  }, [lines, color, width]);
  useEffect(
    () => () => {
      object.geometry.dispose();
      (object.material as THREE.Material).dispose();
    },
    [object],
  );
  return object;
}

/** Plate seams and butts (dark) and block butts (orange) on the plating (ADR 041). */
export function ProductionLines({ seams, blocks }: { seams: number[][]; blocks: number[][] }) {
  const s = useLines(seams, '#1f3b57', 1);
  const b = useLines(blocks, '#e8590c', 2);
  return (
    <>
      <primitive object={s} />
      <primitive object={b} />
    </>
  );
}
