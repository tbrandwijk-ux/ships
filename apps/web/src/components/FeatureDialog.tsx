import type { ReactNode } from 'react';
import { Icon, type IconName } from './Icons';

/**
 * Onshape-style feature dialog, floating over the top-left of the model (ADR 018). Changes
 * apply live; OK keeps them, Annuleren rolls back to where the dialog opened.
 */
export function FeatureDialog({
  title,
  icon,
  onOk,
  onCancel,
  children,
}: {
  title: string;
  icon: IconName;
  onOk: () => void;
  onCancel: () => void;
  children: ReactNode;
}) {
  return (
    <section className="dialog" aria-label={title}>
      <header className="dialog-head">
        <span className="dialog-icon">
          <Icon name={icon} />
        </span>
        <span className="dialog-title">{title}</span>
        <button
          className="dialog-btn ok"
          title="OK: wijzigingen houden"
          aria-label="OK"
          onClick={onOk}
        >
          <Icon name="check" />
        </button>
        <button
          className="dialog-btn cancel"
          title="Annuleren: wijzigingen uit deze dialoog terugdraaien"
          aria-label="Annuleren"
          onClick={onCancel}
        >
          <Icon name="close" />
        </button>
      </header>
      <div className="dialog-body">{children}</div>
    </section>
  );
}
