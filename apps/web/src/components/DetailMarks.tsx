import type { DetailKind, Member } from '@keel/schema';
import { useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { DETAIL_KINDS } from '../workbench';

/** A round symbol with a light rim, drawn once. */
function dotTexture(): THREE.Texture {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  if (g) {
    g.beginPath();
    g.arc(32, 32, 26, 0, Math.PI * 2);
    g.fillStyle = '#ffffff';
    g.fill();
    g.lineWidth = 8;
    g.strokeStyle = 'rgba(0,0,0,0.55)';
    g.stroke();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/**
 * Detail symbols (ADR 042): every slot, collar, scallop, drain hole and cut-out as a dot at
 * screen size, coloured per kind, so details are visible at any zoom. Ship axes, metres.
 */
export function DetailMarks({
  members,
  kinds,
  highlight = null,
  clip = null,
}: {
  members: Member[];
  /** Kinds to show. */
  kinds: ReadonlySet<DetailKind>;
  /** One kind drawn larger, the rest fainter. */
  highlight?: DetailKind | null;
  clip?: THREE.Plane[] | null;
}) {
  const texture = useMemo(() => dotTexture(), []);
  useEffect(() => () => texture.dispose(), [texture]);
  const layers = useMemo(
    () =>
      DETAIL_KINDS.filter((k) => kinds.has(k.kind)).map((k) => {
        const pts: number[] = [];
        for (const m of members)
          for (const d of m.marks ?? [])
            if (d.kind === k.kind) pts.push(d.x_mm / 1000, d.y_mm / 1000, d.z_mm / 1000);
        const geom = new THREE.BufferGeometry();
        geom.setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
        return { ...k, geom, count: pts.length / 3 };
      }),
    [members, kinds],
  );
  useEffect(() => () => layers.forEach((l) => l.geom.dispose()), [layers]);
  return (
    <group>
      {layers.map((l) =>
        l.count === 0 ? null : (
          <points key={l.kind} geometry={l.geom} renderOrder={10} raycast={() => {}}>
            <pointsMaterial
              color={l.color}
              size={highlight === l.kind ? 13 : highlight ? 6 : 9}
              sizeAttenuation={false}
              map={texture}
              transparent
              opacity={highlight && highlight !== l.kind ? 0.45 : 1}
              alphaTest={0.3}
              depthTest={false}
              clippingPlanes={clip ?? []}
            />
          </points>
        ),
      )}
    </group>
  );
}
