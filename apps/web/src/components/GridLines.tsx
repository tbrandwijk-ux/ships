import type { GridLine } from '@keel/schema';
import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { toSegments, type LineStyle } from '../grid';

const COLORS: Record<LineStyle, string> = {
  frame: '#2f6db5',
  boundary: '#d9480f',
  longitudinal: '#6b7785',
};

/** Grid intersection lines, in ship axes (metres). */
export function GridLines({ lines }: { lines: GridLine[] }) {
  const objects = useMemo(() => {
    const segs = toSegments(lines);
    return (Object.keys(segs) as LineStyle[]).map((style) => {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.BufferAttribute(segs[style], 3));
      const material = new THREE.LineBasicMaterial({
        color: COLORS[style],
        transparent: style === 'longitudinal',
        opacity: style === 'longitudinal' ? 0.6 : 1,
      });
      return new THREE.LineSegments(geometry, material);
    });
  }, [lines]);

  useEffect(
    () => () => {
      for (const o of objects) {
        o.geometry.dispose();
        (o.material as THREE.Material).dispose();
      }
    },
    [objects],
  );

  return (
    <group>
      {objects.map((o, i) => (
        <primitive key={i} object={o} />
      ))}
    </group>
  );
}
