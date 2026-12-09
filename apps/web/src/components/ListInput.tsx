import { useState } from 'react';

/** A list of numbers ("-2500; 0; 2500"), committed on Enter or blur. Empty commits null. */
export function ListInput({
  value,
  onCommit,
  disabled,
  label,
  placeholder,
}: {
  value: number[] | null;
  onCommit: (v: number[] | null) => void;
  disabled: boolean;
  label: string;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? (value == null ? '' : value.join('; '));
  function commit() {
    if (draft == null) return;
    setDraft(null);
    if (draft.trim() === '') return onCommit(null);
    const nums = draft
      .split(/[;\s]+/)
      .filter(Boolean)
      .map((t) => Number(t.replace(',', '.')));
    if (nums.every(Number.isFinite)) onCommit(nums);
  }
  return (
    <input
      aria-label={label}
      className="list"
      value={shown}
      placeholder={placeholder}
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
