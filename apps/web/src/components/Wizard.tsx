import type { ConnectionType, Material, Profile, StructuralSystem } from '@keel/schema';
import { CONNECTIONS } from './StructureCard';
import { useState, type ReactNode } from 'react';
import {
  reasons,
  VESSEL_TYPES,
  vesselTypeOf,
  withVesselType,
  type VesselType,
  type WizardAnswers,
} from '../wizard';

/**
 * Set-up (ADR 021, ADR 033, ADR 042): three questions in the Setup inspector (vessel type,
 * framing system, frame spacing); every other choice is folded under "More settings" with
 * its default and why. "Build structure" applies the answers as operations.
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
  /** Always inline in the Setup inspector since ADR 042. */
  inline?: boolean;
}) {
  const [a, setA] = useState(initial);
  const [type, setType] = useState<VesselType>(vesselTypeOf(initial));
  const [more, setMore] = useState(false);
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
    <section className="wizard inline" aria-label="Structure setup">
      <div className="wizard-body">
        <Question
          label="Vessel type"
          why="Sets hull and deckhouse material, framing and how often a web frame comes. Aluminium yacht: longitudinal, web rings every 1200 mm, double bottom and R35 details."
        >
          <Choice
            value={type}
            options={VESSEL_TYPES}
            onChange={(v) => {
              setType(v as VesselType);
              setA(withVesselType(a, v as VesselType));
            }}
          />
        </Question>
        <Question label="Framing system" why={why.system}>
          <Choice
            value={a.system}
            options={[
              ['transverse', 'Transverse'],
              ['longitudinal', 'Longitudinal'],
            ]}
            onChange={(v) => set({ system: v as StructuralSystem })}
          />
        </Question>
        <Question label="Frame spacing" why={why.frameSpacingMm}>
          <input
            className="num"
            type="number"
            aria-label="Frame spacing"
            min={200}
            max={1500}
            step={10}
            value={a.frameSpacingMm}
            onChange={(e) => set({ frameSpacingMm: Number(e.target.value) })}
          />{' '}
          mm
        </Question>
        <button className="wizard-more" aria-expanded={more} onClick={() => setMore(!more)}>
          {more ? '▾' : '▸'} More settings
        </button>
        {more && (
          <>
            <Question label="Longitudinal spacing" why={why.longitudinalSpacingMm}>
              <input
                className="num"
                type="number"
                aria-label="Longitudinal spacing"
                min={100}
                max={2000}
                step={10}
                value={a.longitudinalSpacingMm}
                onChange={(e) => set({ longitudinalSpacingMm: Number(e.target.value) })}
              />{' '}
              mm
            </Question>
            <Question label="Hull material" why={why.material}>
              <Choice
                value={a.material}
                options={[
                  ['steel', 'Steel'],
                  ['aluminium', 'Aluminium'],
                ]}
                onChange={(v) => set({ material: v as Material })}
              />
            </Question>
            <Question label="Web frame every" why={why.webFrameEvery}>
              <select
                aria-label="Web frame every"
                value={a.webFrameEvery}
                onChange={(e) => set({ webFrameEvery: Number(e.target.value) })}
              >
                {[2, 3, 4, 5, 6, 8].map((n) => (
                  <option key={n} value={n}>
                    {n} frames
                  </option>
                ))}
              </select>
            </Question>
            {a.system === 'transverse' ? (
              <Question label="Frame profile" why={why.frameProfile}>
                <select
                  aria-label="Frame profile"
                  value={a.frameProfile}
                  onChange={(e) => set({ frameProfile: e.target.value })}
                >
                  {profileOptions(a.frameProfile)}
                </select>
              </Question>
            ) : (
              <Question label="Longitudinal profile" why={why.longitudinalProfile}>
                <select
                  aria-label="Longitudinal profile"
                  value={a.longitudinalProfile}
                  onChange={(e) => set({ longitudinalProfile: e.target.value })}
                >
                  {profileOptions(a.longitudinalProfile)}
                </select>
              </Question>
            )}
            {a.system === 'transverse' && (
              <>
                <Question label="Frame to deck beam" why={why.deckConnection}>
                  <Choice
                    value={a.deckConnection}
                    options={CONNECTIONS}
                    onChange={(v) => set({ deckConnection: v as ConnectionType })}
                  />
                </Question>
                <Question label="Frame to floor" why={why.bottomConnection}>
                  <Choice
                    value={a.bottomConnection}
                    options={CONNECTIONS}
                    onChange={(v) => set({ bottomConnection: v as ConnectionType })}
                  />
                </Question>
              </>
            )}
            {hasSuperstructure ? (
              <Question label="Deckhouse material" why={why.superstructureMaterial}>
                <Choice
                  value={a.superstructureMaterial ?? ''}
                  options={[
                    ['', 'As hull'],
                    ['steel', 'Steel'],
                    ['aluminium', 'Aluminium'],
                  ]}
                  onChange={(v) => set({ superstructureMaterial: (v || null) as Material | null })}
                />
              </Question>
            ) : (
              <p className="muted">
                No deckhouse found: the model has one solid. Deckhouses are recognised as separate
                solids in the STEP file.
              </p>
            )}
            <p className="wizard-later">
              Deckhouse walls, deck beams and wall stiffeners follow the hull grid.
            </p>
          </>
        )}
      </div>
      <footer className="wizard-foot">
        <button className="k-link" onClick={onClose}>
          Skip
        </button>
        <span className="sep-flex" />
        <button className="k-btn primary" disabled={busy} onClick={() => onApply(a)}>
          Build structure
        </button>
      </footer>
    </section>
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
