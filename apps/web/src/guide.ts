/**
 * The guided workflow (ADR 019): four steps from hull to structure, the next one lit up,
 * and one line of help that says what the user can do right now.
 */

export type StepId = 'shell' | 'grid' | 'structure' | 'superstructure' | 'detail' | 'production';
export type StepState = 'done' | 'current' | 'todo' | 'soon';

/** One thing a step covers, and whether Keel can do it yet. */
export interface RouteItem {
  label: string;
  ready: boolean;
}

export interface RouteStep {
  id: StepId;
  label: string;
  /** Shipbuilding phase the step belongs to. */
  phase: string;
  /** What the user does in this step, one sentence. */
  goal: string;
  items: RouteItem[];
}

/**
 * The whole route from skin model to production-ready structure (ADR 020). Steps whose items
 * are not built yet show as "komt nog", so the user sees where the route goes.
 */
export const ROUTE: RouteStep[] = [
  {
    id: 'shell',
    label: 'Romp',
    phase: 'Model',
    goal: 'Lees het huidmodel in (STEP of IGES), inclusief opbouw.',
    items: [
      { label: 'Huidmodel inlezen en controleren', ready: true },
      { label: 'Romp en dekhuizen herkennen', ready: true },
    ],
  },
  {
    id: 'grid',
    label: 'Opzet',
    phase: 'Model',
    goal: 'Beantwoord een paar vragen die de standaardopbouw van romp en opbouw bepalen.',
    items: [
      { label: 'Materiaal romp en opbouw', ready: true },
      { label: 'Spantsysteem, spantafstand en webspanten', ready: true },
      { label: 'Profielen', ready: true },
      { label: 'Verbindingen (knieplaten, wrangen)', ready: true },
    ],
  },
  {
    id: 'structure',
    label: 'Hoofdconstructie',
    phase: 'Constructie',
    goal: 'Controleer de automatisch gegenereerde rompconstructie en pas aan waar nodig.',
    items: [
      { label: 'Huid- en dekplaten met dikte', ready: true },
      { label: 'Schotten, spanten en webspanten', ready: true },
      { label: 'Langsspanten en zaathouten', ready: true },
      { label: 'Wrangen, dekbalken en knieplaten; per spantbereik aan te passen', ready: true },
      { label: 'Zelf platen en verstijvers plaatsen', ready: true },
      { label: 'Profielen en materiaal', ready: true },
    ],
  },
  {
    id: 'superstructure',
    label: 'Opbouw',
    phase: 'Constructie',
    goal: 'Controleer de constructie van de dekhuizen.',
    items: [
      { label: 'Dekhuiswanden en dekken', ready: true },
      { label: 'Dekbalken en wandverstijvers', ready: true },
      { label: 'Materiaal opbouw (staal of aluminium)', ready: true },
    ],
  },
  {
    id: 'detail',
    label: 'Detaillering',
    phase: 'Detail',
    goal: 'Maak de constructie bouwbaar: doorvoeringen, gaten en verbindingen.',
    items: [
      { label: 'Uitsparingen voor langsspanten in spanten en schotten', ready: false },
      { label: 'Las- en lekgaten', ready: false },
      { label: 'Kraagplaten rond doorvoeringen', ready: false },
      { label: 'Plaatnaden en lasnaden', ready: false },
      { label: 'Dikte- en lascorrecties', ready: false },
    ],
  },
  {
    id: 'production',
    label: 'Productie',
    phase: 'Productie',
    goal: 'Maak de onderdelen klaar voor de werkplaats.',
    items: [
      { label: 'Platen opdelen op plaatmaat', ready: false },
      { label: 'Nesten op standaard plaatformaten', ready: false },
      { label: 'Onderdelenlijst met gewichten', ready: false },
      { label: 'Snijbestanden (DXF) en STEP-export', ready: false },
      { label: 'Werktekeningen per sectie', ready: false },
    ],
  },
];

export interface Step {
  id: StepId;
  label: string;
  phase: string;
  state: StepState;
}

const CONFIRMED: StepId[] = ['grid', 'structure', 'superstructure'];

/** A step is "soon" while none of its items is built. Built steps 2 to 4 count as done once
 * the user confirmed their dialog with ✓; the first step not done is the current one. */
export function steps(hasShell: boolean, checked: ReadonlySet<StepId>): Step[] {
  const soon = (r: RouteStep) => !r.items.some((i) => i.ready);
  const done = (id: StepId) =>
    id === 'shell' ? hasShell : CONFIRMED.includes(id) && hasShell && checked.has(id);
  const current = ROUTE.find((r) => !soon(r) && !done(r.id))?.id;
  return ROUTE.map((r) => ({
    id: r.id,
    label: r.label,
    phase: r.phase,
    state: soon(r) ? 'soon' : done(r.id) ? 'done' : r.id === current ? 'current' : 'todo',
  }));
}

export interface HintContext {
  hasShell: boolean;
  step: StepId | null;
  dialog: StepId | null;
  /** Current step, or null when every built step is done. */
  member: { name: string; movable: boolean } | null;
  place: { kind: 'plate' | 'stiffener'; picking: boolean } | null;
  busy: boolean;
  wizard?: boolean;
  /** Copy to a range is picking frames (ADR 032). */
  range?: boolean;
  /** Generation progress while the structure is built in the background (ADR 028). */
  progress?: { done: number; total: number } | null;
}

/** One line: what the user can do now. Most specific context first. */
export function hint(c: HintContext): string {
  if (!c.hasShell) return 'Laad een romp (STEP of IGES) om te beginnen.';
  if (c.wizard)
    return 'Beantwoord de drie vragen en kies Constructie maken. De standaardantwoorden zijn al ingevuld.';
  if (c.progress)
    return c.progress.total > 0
      ? `Constructie wordt gegenereerd: ${c.progress.done} van ${c.progress.total} onderdelen…`
      : 'Constructie wordt voorbereid…';
  if (c.range)
    return 'Kopiëren naar een bereik: klik in het model het eerste en dan het laatste spant. Esc annuleert.';
  if (c.place?.picking) return 'Klik in het model het onderdeel aan dat de grens vormt.';
  if (c.place)
    return `Klik in het model waar de ${
      c.place.kind === 'plate' ? 'plaat' : 'verstijver'
    } moet komen: de blauwe plaat toont hem, begrensd door de schotten en dekken eromheen. Of typ de positie. Esc sluit.`;
  if (c.member)
    return c.member.movable
      ? `${c.member.name}: wijzig de maten in het balkje of sleep de pijl om te verplaatsen. Wijzigingen gelden direct, Ctrl+Z draait terug. Meer toont alle details.`
      : `${c.member.name}: wijzig de maten in het balkje. Wijzigingen gelden direct, Ctrl+Z draait terug. Meer toont alle details.`;
  if (c.dialog === 'grid')
    return 'Controleer de spantafstand per zone en de langsafstand. De constructie volgt direct. ✓ als het klopt.';
  if (c.dialog === 'structure')
    return 'Controleer materiaal, profielen en schotten van de automatische constructie. ✓ als het klopt.';
  if (c.dialog === 'superstructure')
    return 'Controleer wanden, dekbalken en verstijvers van de dekhuizen. ✓ als het klopt.';
  if (c.dialog === 'detail' || c.dialog === 'production')
    return 'Deze stap komt nog. Hier zie je wat hij gaat doen.';
  if (c.dialog === 'shell') return 'Gegevens van de ingelezen romp.';
  if (c.busy) return 'Constructie wordt bijgewerkt…';
  if (c.step === 'grid')
    return 'Volgende stap: de opzet. Klik op Opzet bovenaan en beantwoord een paar vragen over de constructie.';
  if (c.step === 'structure')
    return 'Volgende stap: controleer de automatisch gegenereerde hoofdconstructie. Klik op Hoofdconstructie.';
  if (c.step === 'superstructure')
    return 'Volgende stap: controleer de opbouw (dekhuizen). Klik op Opbouw.';
  if (c.step === null)
    return 'Hoofdconstructie en opbouw zijn gecontroleerd. Pas aan waar nodig: klik een onderdeel, of voeg zelf iets toe met Plaatsen.';
  return 'Klik een onderdeel om het te wijzigen. Rechtsklik voor verbergen of isoleren. Plaatsen voegt zelf iets toe.';
}

const KEY = 'keel.checked.';

export function loadChecked(shellId: string): Set<StepId> {
  try {
    const raw = localStorage.getItem(KEY + shellId);
    return new Set(raw ? (JSON.parse(raw) as StepId[]) : []);
  } catch {
    return new Set();
  }
}

export function saveChecked(shellId: string, checked: ReadonlySet<StepId>) {
  try {
    localStorage.setItem(KEY + shellId, JSON.stringify([...checked]));
  } catch {
    // Private mode or full storage: the guide just starts over next time.
  }
}
