import type { GeneratorParams, Production } from '@keel/schema';
import { tonnes } from '../status';
import { BLOCK_COLORS } from '../production';
import { SpacingInput } from './SpacingInput';

/**
 * Production view (ADR 041): blocks with frames and weight, plate count and plates over
 * size, and the three sizes that drive the division.
 */
export function ProductionCard({
  production,
  weights,
  params,
  busy,
  onParams,
  onClose,
}: {
  production: Production | null;
  weights: number[];
  params: GeneratorParams;
  busy: boolean;
  onParams: (p: Partial<GeneratorParams>) => void;
  onClose: () => void;
}) {
  const plates = production?.plates ?? [];
  const largest = plates.reduce((a, p) => Math.max(a, p.area_m2), 0);
  return (
    <div className="prod-card" role="dialog" aria-label="Productie">
      <div className="row">
        <span className="card-title">Productie</span>
        <button className="link" aria-label="Productie sluiten" onClick={onClose}>
          ×
        </button>
      </div>
      {!production ? (
        <p className="muted small">Plaatverdeling wordt berekend…</p>
      ) : (
        <>
          <table className="prod-blocks">
            <tbody>
              {production.blocks.map((b, i) => (
                <tr key={b.id}>
                  <td>
                    <span
                      className="swatch"
                      style={{ background: BLOCK_COLORS[i % BLOCK_COLORS.length] }}
                    />
                    {b.name}
                  </td>
                  <td className="muted">
                    Fr {b.from_frame ?? '–'}–{b.to_frame ?? '–'}
                  </td>
                  <td>{tonnes(weights[i] ?? 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="small">
            {plates.filter((p) => p.part === 'shell').length} huidplaten,{' '}
            {plates.filter((p) => p.part === 'deck').length} dekplaten · grootste{' '}
            {largest.toLocaleString('nl-NL', { maximumFractionDigits: 1 })} m²
          </p>
          {production.oversize.length > 0 && (
            <p className="small prod-over">
              Te groot voor de plaatmaat: {production.oversize.slice(0, 8).join(', ')}
              {production.oversize.length > 8 ? '…' : ''}
            </p>
          )}
        </>
      )}
      <div className="prod-sizes">
        {(
          [
            ['plate_length_mm', 'Plaatlengte'],
            ['plate_width_mm', 'Plaatbreedte'],
            ['block_length_mm', 'Bloklengte'],
          ] as const
        ).map(([key, label]) => (
          <label key={key}>
            <span className="muted small">{label}</span>
            <SpacingInput
              label={label}
              value={params[key]}
              disabled={busy}
              onCommit={(v) => v != null && onParams({ [key]: v })}
            />
          </label>
        ))}
      </div>
      <p className="muted small">
        Naden en lassen donker, bloklassen oranje. Kleuren in het model: per blok.
      </p>
    </div>
  );
}
