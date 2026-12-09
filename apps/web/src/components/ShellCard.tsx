import type { Shell } from '@keel/schema';
import { Fragment, useState } from 'react';
import { mainDimensions, metres } from '../format';

/** Small info card; "Meer" opens the details (progressive disclosure). */
export function ShellCard({ shell }: { shell: Shell }) {
  const [open, setOpen] = useState(false);
  const d = mainDimensions(shell.bbox);
  return (
    <div className="card">
      <div className="card-title">{shell.filename}</div>
      <div className="card-row">
        {metres(d.length)} × {metres(d.beam)} × {metres(d.depth)}
      </div>
      {shell.issues
        .filter((i) => i.severity !== 'info')
        .map((i) => (
          <div key={i.code} className={`issue ${i.severity}`}>
            {i.message}
          </div>
        ))}
      <button className="link" onClick={() => setOpen(!open)}>
        {open ? 'Minder' : 'Meer'}
      </button>
      {open && (
        <dl className="details">
          <dt>Formaat</dt>
          <dd>{shell.format.toUpperCase()}</dd>
          <dt>Vlakken</dt>
          <dd>{shell.stats.face_count}</dd>
          {shell.parts.map((p) => (
            <Fragment key={p.kind}>
              <dt>{p.kind === 'deck' ? 'Dek' : 'Romp'}</dt>
              <dd>
                {p.face_count} {p.face_count === 1 ? 'vlak' : 'vlakken'}, {p.area_m2.toFixed(1)} m²
              </dd>
            </Fragment>
          ))}
          <dt>Oppervlak</dt>
          <dd>{shell.stats.surface_area_m2.toFixed(1)} m²</dd>
          <dt>Gesloten</dt>
          <dd>{shell.stats.closed ? 'ja' : 'nee'}</dd>
          {shell.stats.volume_m3 != null && (
            <>
              <dt>Volume</dt>
              <dd>{shell.stats.volume_m3.toFixed(1)} m³</dd>
            </>
          )}
          <dt>Import</dt>
          <dd>
            {shell.import_ms.toFixed(0)} ms + {shell.tessellation_ms.toFixed(0)} ms mesh
          </dd>
        </dl>
      )}
    </div>
  );
}
