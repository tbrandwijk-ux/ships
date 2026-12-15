import { useState } from 'react';
import type { Tick } from '../workbench';

/**
 * Frame ruler (ADR 042): every frame of the ship as a tick, web frames and bulkheads marked,
 * the selected frame dark, a copy range amber. Click a frame to select it and look at its
 * section; the arrows step one frame aft or fore.
 */
export function FrameRuler({
  ticks,
  current,
  inRange,
  onFrame,
  onHover,
}: {
  ticks: Tick[];
  current: number | null;
  inRange?: ReadonlySet<number> | null;
  onFrame: (frame: number) => void;
  onHover?: (frame: number | null) => void;
}) {
  const [hover, setHover] = useState<number | null>(null);
  if (ticks.length === 0) return null;
  const idx = current == null ? -1 : ticks.findIndex((t) => t.frame === current);
  // Label every n-th frame so numbers never crowd.
  const every = Math.max(1, Math.ceil(ticks.length / 24));
  const step = (d: number) => {
    const next = ticks[Math.min(ticks.length - 1, Math.max(0, (idx < 0 ? 0 : idx) + d))];
    if (next) onFrame(next.frame);
  };
  const shown = hover ?? current;
  const shownIdx = shown == null ? -1 : ticks.findIndex((t) => t.frame === shown);
  return (
    <div className="k-float k-ruler" aria-label="Frame ruler">
      <button className="k-ruler-step" aria-label="Previous frame" onClick={() => step(-1)}>
        ‹
      </button>
      <div
        className="k-ruler-track"
        onMouseLeave={() => {
          setHover(null);
          onHover?.(null);
        }}
      >
        {shownIdx >= 0 && (
          <span
            className="k-ruler-label"
            style={{ left: `${((shownIdx + 0.5) / ticks.length) * 100}%` }}
          >
            Fr {shown}
          </span>
        )}
        {ticks.map((t, i) => {
          const cls = [
            'k-tick',
            t.kind !== 'frame' ? t.kind : '',
            t.frame === current ? 'on' : '',
            inRange?.has(t.frame) ? 'in-range' : '',
          ]
            .filter(Boolean)
            .join(' ');
          return (
            <button
              key={t.frame}
              className={cls}
              aria-label={`Frame ${t.frame}`}
              title={`Fr ${t.frame} · x ${Math.round(t.x)} mm${t.kind === 'frame' ? '' : t.kind === 'web' ? ' · web frame' : ' · bulkhead'}`}
              onMouseEnter={() => {
                setHover(t.frame);
                onHover?.(t.frame);
              }}
              onClick={() => onFrame(t.frame)}
            >
              <i />
              <span>{i % every === 0 ? t.frame : ''}</span>
            </button>
          );
        })}
      </div>
      <button className="k-ruler-step" aria-label="Next frame" onClick={() => step(1)}>
        ›
      </button>
      <div className="k-ruler-legend">
        <span>
          <i style={{ background: 'var(--kind-web)' }} />
          Web frame
        </span>
        <span>
          <i style={{ background: 'var(--kind-bulkhead)' }} />
          Bulkhead
        </span>
      </div>
    </div>
  );
}
