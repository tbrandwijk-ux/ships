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
      aria-label="Copy to a range"
      onPointerDown={(e) => e.stopPropagation()}
    >
      <header className="selbar-head">
        <span className="selbar-title">Copy {member.name}</span>
      </header>
      <p className="selbar-note">
        {from == null
          ? 'Click the first frame of the range, in the model or the ruler.'
          : 'Now click the last frame.'}
      </p>
      {to != null && (
        <p className="selbar-range">
          Fr {from ?? to} – Fr {to} · {count} {what}
        </p>
      )}
      <div className="selbar-actions">
        <button className="selbar-btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </section>
  );
}
