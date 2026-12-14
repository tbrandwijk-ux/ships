import type { ConnectionType, Material, Profile, StructuralSystem } from '@keel/schema';
import { CONNECTIONS } from './StructureCard';
import { useState, type ReactNode } from 'react';
import { reasons, type WizardAnswers } from '../wizard';
import { Icon } from './Icons';

/**
 * Set-up wizard (ADR 021): two short pages, hull and superstructure. Each question shows the
 * default and why. "Constructie maken" applies the answers as operations.
 */
export function Wizard({
  initial,
  lengthM,
  hasSuperstructure,
  profiles,
  busy,
  onApply,
  onClose,
}: {
  initial: WizardAnswers;
  lengthM: number;
  hasSuperstructure: boolean;
  profiles: Profile[];
  busy: boolean;
  onApply: (answers: WizardAnswers) => void;
  onClose: () => void;
}) {
  const [a, setA] = useState(initial);
  const [page, setPage] = useState<'hull' | 'house'>('hull');
  const why = reasons(lengthM);
  const set = (patch: Partial<WizardAnswers>) => setA({ ...a, ...patch });
  const profileOptions = (current: string) => (
    <>
      {!profiles.some((p) => p.designation === current) && current && (
        <option value={current}>{current}</option>
      )}
      {profiles.map((p) => (
        <option key={p.designation} value={p.designation}>
          {p.designation}
        </option>
      ))}
    </>
  );

  return (
    <div className="wizard-backdrop">
      <section className="wizard" aria-label="Opzet van de constructie">
        <header className="wizard-head">
          <span className="dialog-icon">
            <Icon name="generate" />
          </span>
          <div>
            <div className="dialog-title">Opzet van de constructie</div>
            <div className="muted small">
              Een paar vragen bepalen de standaardopbouw. Alles blijft daarna aan te passen.
            </div>
          </div>
          <button className="dialog-btn cancel" aria-label="Sluiten" onClick={onClose}>
            <Icon name="close" />
          </button>
        </header>
        <nav className="wizard-tabs">
          <button className={page === 'hull' ? 'on' : ''} onClick={() => setPage('hull')}>
            1. Romp
          </button>
          <button className={page === 'house' ? 'on' : ''} onClick={() => setPage('house')}>
            2. Opbouw
          </button>
        </nav>
        <div className="wizard-body">
          {page === 'hull' ? (
            <>
              <Question label="Materiaal romp" why={why.material}>
                <Choice
                  value={a.material}
                  options={[
                    ['steel', 'Staal'],
                    ['aluminium', 'Aluminium'],
                  ]}
                  onChange={(v) => set({ material: v as Material })}
                />
              </Question>
              <Question label="Spantsysteem" why={why.system}>
                <Choice
                  value={a.system}
                  options={[
                    ['transverse', 'Dwarsgespant'],
                    ['longitudinal', 'Langsgespant'],
                  ]}
                  onChange={(v) => set({ system: v as StructuralSystem })}
                />
              </Question>
              <Question label="Spantafstand" why={why.frameSpacingMm}>
                <input
                  className="num"
                  type="number"
                  aria-label="Spantafstand"
                  min={200}
                  max={1500}
                  step={10}
                  value={a.frameSpacingMm}
                  onChange={(e) => set({ frameSpacingMm: Number(e.target.value) })}
                />{' '}
                mm
              </Question>
              <Question label="Webspant om de" why={why.webFrameEvery}>
                <select
                  aria-label="Webspant om de"
                  value={a.webFrameEvery}
                  onChange={(e) => set({ webFrameEvery: Number(e.target.value) })}
                >
                  {[2, 3, 4, 5, 6, 8].map((n) => (
                    <option key={n} value={n}>
                      {n} spanten
                    </option>
                  ))}
                </select>
              </Question>
              {a.system === 'transverse' ? (
                <Question label="Spantprofiel" why={why.frameProfile}>
                  <select
                    aria-label="Spantprofiel"
                    value={a.frameProfile}
                    onChange={(e) => set({ frameProfile: e.target.value })}
                  >
                    {profileOptions(a.frameProfile)}
                  </select>
                </Question>
              ) : (
                <Question label="Langsspantprofiel" why={why.longitudinalProfile}>
                  <select
                    aria-label="Langsspantprofiel"
                    value={a.longitudinalProfile}
                    onChange={(e) => set({ longitudinalProfile: e.target.value })}
                  >
                    {profileOptions(a.longitudinalProfile)}
                  </select>
                </Question>
              )}
              {a.system === 'transverse' && (
                <>
                  <Question label="Spant aan dekbalk" why={why.deckConnection}>
                    <Choice
                      value={a.deckConnection}
                      options={CONNECTIONS}
                      onChange={(v) => set({ deckConnection: v as ConnectionType })}
                    />
                  </Question>
                  <Question label="Spant aan wrang" why={why.bottomConnection}>
                    <Choice
                      value={a.bottomConnection}
                      options={CONNECTIONS}
                      onChange={(v) => set({ bottomConnection: v as ConnectionType })}
                    />
                  </Question>
                </>
              )}
            </>
          ) : (
            <>
              {hasSuperstructure ? (
                <Question label="Materiaal opbouw" why={why.superstructureMaterial}>
                  <Choice
                    value={a.superstructureMaterial ?? ''}
                    options={[
                      ['', 'Als romp'],
                      ['steel', 'Staal'],
                      ['aluminium', 'Aluminium'],
                    ]}
                    onChange={(v) =>
                      set({ superstructureMaterial: (v || null) as Material | null })
                    }
                  />
                </Question>
              ) : (
                <p className="muted">
                  Geen opbouw gevonden: het model heeft één solid. Dekhuizen worden herkend als
                  aparte solids in het STEP-bestand.
                </p>
              )}
              <p className="wizard-later">
                Dekhuiswanden, dekbalken en wandverstijvers volgen het raster van de romp.
              </p>
            </>
          )}
        </div>
        <footer className="wizard-foot">
          <button className="link" onClick={onClose}>
            Overslaan
          </button>
          <span className="sep-flex" />
          {page === 'hull' ? (
            <button className="primary" onClick={() => setPage('house')}>
              Volgende: opbouw
            </button>
          ) : (
            <>
              <button className="secondary" onClick={() => setPage('hull')}>
                Terug
              </button>
              <button className="primary" disabled={busy} onClick={() => onApply(a)}>
                Constructie maken
              </button>
            </>
          )}
        </footer>
      </section>
    </div>
  );
}

function Question({ label, why, children }: { label: string; why: string; children: ReactNode }) {
  return (
    <div className="question">
      <div className="question-row">
        <span className="question-label">{label}</span>
        <span className="question-input">{children}</span>
      </div>
      <p className="question-why">{why}</p>
    </div>
  );
}

function Choice({
  value,
  options,
  onChange,
}: {
  value: string;
  options: [string, string][];
  onChange: (v: string) => void;
}) {
  return (
    <span className="seg-choice" role="radiogroup">
      {options.map(([v, label]) => (
        <button
          key={v}
          role="radio"
          aria-checked={value === v}
          className={value === v ? 'on' : ''}
          onClick={() => onChange(v)}
        >
          {label}
        </button>
      ))}
    </span>
  );
}

/**
 * The wizard's frame while the structure is still being generated (ADR 028): the questions
 * need the current answers, so they follow once generation is done.
 */
export function WizardPending({
  progress,
  onClose,
}: {
  progress: { done: number; total: number } | null;
  onClose: () => void;
}) {
  return (
    <div className="wizard-backdrop">
      <section className="wizard" aria-label="Opzet van de constructie" aria-busy="true">
        <header className="wizard-head">
          <span className="dialog-icon">
            <Icon name="generate" />
          </span>
          <div>
            <div className="dialog-title">Opzet van de constructie</div>
            <div className="muted small">
              Een paar vragen bepalen de standaardopbouw. Alles blijft daarna aan te passen.
            </div>
          </div>
          <button className="dialog-btn cancel" aria-label="Sluiten" onClick={onClose}>
            <Icon name="close" />
          </button>
        </header>
        <div className="wizard-body wizard-pending" role="status">
          <span className="spinner" aria-hidden="true" />
          <span>
            {progress && progress.total > 0
              ? `Constructie wordt geladen: ${progress.done} van ${progress.total} onderdelen…`
              : 'Constructie wordt geladen…'}
            <br />
            <span className="muted small">De vragen verschijnen zodra dit klaar is.</span>
          </span>
        </div>
      </section>
    </div>
  );
}
