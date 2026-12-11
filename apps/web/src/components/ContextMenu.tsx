import { useEffect, useRef } from 'react';
import { Icon, type IconName } from './Icons';

export interface MenuItem {
  label: string;
  icon?: IconName;
  danger?: boolean;
  disabled?: boolean;
  onClick: () => void;
}

/** Right-click menu at the cursor (ADR 018). Closes on a click elsewhere or Escape. */
export function ContextMenu({
  x,
  y,
  title,
  items,
  onClose,
}: {
  x: number;
  y: number;
  title?: string;
  items: MenuItem[];
  onClose: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    function onDown(e: PointerEvent) {
      if (!ref.current?.contains(e.target as Node)) onClose();
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('pointerdown', onDown, true);
    window.addEventListener('keydown', onKey);
    return () => {
      window.removeEventListener('pointerdown', onDown, true);
      window.removeEventListener('keydown', onKey);
    };
  }, [onClose]);
  // Keep the menu inside the window.
  const left = Math.min(x, window.innerWidth - 210);
  const top = Math.min(y, window.innerHeight - 40 - items.length * 30);
  return (
    <div
      ref={ref}
      className="menu"
      role="menu"
      style={{ left, top }}
      onContextMenu={(e) => e.preventDefault()}
    >
      {title && <div className="menu-title">{title}</div>}
      {items.map((it) => (
        <button
          key={it.label}
          role="menuitem"
          className={`menu-item${it.danger ? ' danger' : ''}`}
          disabled={it.disabled}
          onClick={() => {
            onClose();
            it.onClick();
          }}
        >
          <span className="menu-icon">{it.icon && <Icon name={it.icon} size={15} />}</span>
          {it.label}
        </button>
      ))}
    </div>
  );
}
