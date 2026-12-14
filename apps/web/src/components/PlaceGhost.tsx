import { Html } from '@react-three/drei';
import type { PlacePreview } from '../place';

/** Thickness of the ghost plate along its normal, metres: thin but always visible. */
const GHOST_M = 0.03;

/**
 * Click-to-add (ADR 034): a see-through plate where a click would place the member, with a
 * label saying what and up to where. World axes are ship axes in metres.
 */
export function PlaceGhost({ preview }: { preview: PlacePreview }) {
  const size = [0, 1, 2].map((i) =>
    Math.max((preview.max[i]! - preview.min[i]!) / 1000, GHOST_M),
  ) as [number, number, number];
  const centre = [0, 1, 2].map((i) => (preview.max[i]! + preview.min[i]!) / 2000) as [
    number,
    number,
    number,
  ];
  return (
    <group position={centre}>
      <mesh raycast={() => {}} renderOrder={10}>
        <boxGeometry args={size} />
        <meshBasicMaterial color="#2f80d1" transparent opacity={0.28} depthWrite={false} />
      </mesh>
      <Html zIndexRange={[25, 0]} style={{ pointerEvents: 'none' }}>
        <div className="drag-label">{preview.label}</div>
      </Html>
    </group>
  );
}
