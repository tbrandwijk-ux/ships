import { useState } from 'react';

/** Numeric input that commits on Enter or blur; Escape reverts. Empty commits null. */
export function SpacingInput({
  value,
  onCommit,
  disabled,
  label,
  placeholder,
}: {
  value: number | null;
  onCommit: (v: number | null) => void;
  disabled: boolean;
  label: string;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? (value == null ? '' : String(value));
  function commit() {
    if (draft == null) return;
    const v = draft.trim() === '' ? null : Number(draft);
    setDraft(null);
    if (v !== value && (v == null || Number.isFinite(v))) onCommit(v);
  }
  return (
    <input
      aria-label={label}
      className="num"
      inputMode="numeric"
      placeholder={placeholder}
      value={shown}
      disabled={disabled}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') (e.target as HTMLInputElement).blur();
        if (e.key === 'Escape') setDraft(null);
      }}
    />
  );
}
