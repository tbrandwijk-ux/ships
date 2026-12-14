import { Html, Line } from '@react-three/drei';
import { useState } from 'react';
import type { PositionDim } from '../place';

const m = (p: [number, number, number]) => p.map((v) => v / 1000) as [number, number, number];

/**
 * A dimension in the model (ADR 038): a line from the reference to the member with a label
 * in the middle. Click the label to type a new value; Enter applies it, Esc cancels.
 */
export function DimLabel({
  dim,
  busy,
  onSet,
}: {
  dim: PositionDim;
  busy: boolean;
  onSet: (value: number) => void;
}) {
  const [text, setText] = useState<string | null>(null);
  const mid = m(dim.from.map((v, i) => (v + dim.to[i]!) / 2) as [number, number, number]);
  return (
    <>
      <Line points={[m(dim.from), m(dim.to)]} color="#2f6da3" lineWidth={1.5} dashed={false} />
      {[dim.from, dim.to].map((p, i) => (
        <mesh key={i} position={m(p)} raycast={() => {}}>
          <sphereGeometry args={[0.06, 12, 12]} />
          <meshBasicMaterial color="#2f6da3" />
        </mesh>
      ))}
      <Html position={mid} center zIndexRange={[22, 0]}>
        {text == null ? (
          <button
            className="dim-label"
            title="Klik om een nieuwe waarde te typen"
            disabled={busy}
            onClick={() => setText(String(dim.value))}
          >
            {dim.text}
          </button>
        ) : (
          <form
            className="dim-label editing"
            onSubmit={(e) => {
              e.preventDefault();
              const v = Number(text.replace(',', '.'));
              setText(null);
              if (Number.isFinite(v) && v !== dim.value) onSet(v);
            }}
          >
            <input
              aria-label="Nieuwe maat"
              autoFocus
              inputMode="decimal"
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => e.key === 'Escape' && setText(null)}
              onBlur={() => setText(null)}
            />
            <span>{dim.unit}</span>
          </form>
        )}
      </Html>
    </>
  );
}
