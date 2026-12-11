/**
 * The guided workflow (ADR 019): four steps from hull to structure, the next one lit up,
 * and one line of help that says what the user can do right now.
 */

export type StepId = 'shell' | 'grid' | 'structure' | 'edit';
export type StepState = 'done' | 'current' | 'todo';

export interface Step {
  id: StepId;
  label: string;
  state: StepState;
}

const LABELS: Record<StepId, string> = {
  shell: 'Romp laden',
  grid: 'Raster controleren',
  structure: 'Constructie controleren',
  edit: 'Aanpassen en aanvullen',
};

/** Steps 2 and 3 count as done once the user confirmed their dialog with ✓. */
export function steps(hasShell: boolean, checked: ReadonlySet<StepId>): Step[] {
  const done = (id: StepId) =>
    id === 'shell' ? hasShell : id === 'edit' ? false : hasShell && checked.has(id);
  const order: StepId[] = ['shell', 'grid', 'structure', 'edit'];
  const current = order.find((id) => !done(id)) ?? 'edit';
  return order.map((id) => ({
    id,
    label: LABELS[id],
    state: done(id) ? 'done' : id === current ? 'current' : 'todo',
  }));
}

export interface HintContext {
  hasShell: boolean;
  step: StepId;
  dialog: 'shell' | 'grid' | 'structure' | null;
  member: { name: string; movable: boolean } | null;
  place: { kind: 'plate' | 'stiffener'; picking: boolean } | null;
  busy: boolean;
}

/** One line: what the user can do now. Most specific context first. */
export function hint(c: HintContext): string {
  if (!c.hasShell) return 'Laad een romp (STEP of IGES) om te beginnen.';
  if (c.place?.picking) return 'Klik in het model het onderdeel aan dat de grens vormt.';
  if (c.place)
    return `Kies het vlak en klik in het model waar de ${
      c.place.kind === 'plate' ? 'plaat' : 'verstijver'
    } moet komen. Of typ de positie en druk op Plaatsen.`;
  if (c.member)
    return c.member.movable
      ? `Sleep de pijl om ${c.member.name} te verplaatsen, of wijzig de maten in het venster. ✓ bevestigt, ✕ draait terug.`
      : `Wijzig de maten van ${c.member.name} in het venster. ✓ bevestigt, ✕ draait terug.`;
  if (c.dialog === 'grid')
    return 'Controleer de spantafstand per zone en de langsafstand. De constructie volgt direct. ✓ als het klopt.';
  if (c.dialog === 'structure')
    return 'Controleer materiaal, profielen en schotten van de automatische constructie. ✓ als het klopt.';
  if (c.dialog === 'shell') return 'Gegevens van de ingelezen romp.';
  if (c.busy) return 'Constructie wordt bijgewerkt…';
  if (c.step === 'grid')
    return 'Volgende stap: controleer het raster (spantafstanden). Klik op Raster.';
  if (c.step === 'structure')
    return 'Volgende stap: controleer de automatisch gegenereerde constructie. Klik op Constructie.';
  return 'Klik een onderdeel om het te wijzigen. Rechtsklik voor verbergen of isoleren. Plaat of Verstijver voegt zelf iets toe.';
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
