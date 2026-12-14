import type { Member } from '@keel/schema';
import { kindLabel } from './StructureCard';

/**
 * Copy to a range of frames by clicking in the model (ADR 032): first click the first frame,
 * then the last. While the cursor moves, the members that would get the copy are tinted.
 */
export function RangeBar({
  member,
  from,
  to,
  count,
  onCancel,
}: {
  member: Member;
  from: number | null;
  to: number | null;
  count: number;
  onCancel: () => void;
}) {
  const what = kindLabel(member.kind).toLowerCase();
  return (
    <section
      className="selbar"
      aria-label="Kopiëren naar een bereik"
      onPointerDown={(e) => e.stopPropagation()}
    >
      <header className="selbar-head">
        <span className="selbar-title">Kopieer {member.name}</span>
      </header>
      <p className="selbar-note">
        {from == null
          ? 'Klik in het model op het eerste spant van het bereik.'
          : 'Klik nu op het laatste spant.'}
      </p>
      {to != null && (
        <p className="selbar-range">
          Fr {from ?? to} – Fr {to} · {count} {what}
        </p>
      )}
      <div className="selbar-actions">
        <button className="selbar-btn" onClick={onCancel}>
          Annuleren
        </button>
      </div>
    </section>
  );
}
