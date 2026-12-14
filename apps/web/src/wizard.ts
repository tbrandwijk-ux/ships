import type {
  ConnectionType,
  GeneratorParams,
  Grid,
  Material,
  StructuralSystem,
} from '@keel/schema';
import type { GridOp } from './api';

/**
 * The set-up wizard (ADR 021): a few questions that fix the default structural arrangement,
 * separately for hull and superstructure. Answers turn into ordinary operations, so the wizard
 * can be re-run and every answer is undoable.
 */
export interface WizardAnswers {
  material: Material;
  system: StructuralSystem;
  frameSpacingMm: number;
  webFrameEvery: number;
  frameProfile: string;
  longitudinalProfile: string;
  superstructureMaterial: Material | null;
  deckConnection: ConnectionType;
  bottomConnection: ConnectionType;
}

/** Ships shorter than this are usually transversely framed (same limit as the generator). */
export const LONGITUDINAL_FROM_M = 60;

/** Current answers: what the model has now (resolved parameters and the grid). */
export function currentAnswers(resolved: GeneratorParams, grid: Grid): WizardAnswers {
  const zones = grid.frames.zones;
  const mid = zones.find((z) => z.id === 'mid') ?? zones[Math.floor(zones.length / 2)];
  const systems = Object.values(resolved.systems);
  return {
    material: resolved.material,
    system: systems.includes('longitudinal') ? 'longitudinal' : 'transverse',
    frameSpacingMm: mid?.frame_spacing_mm ?? 500,
    webFrameEvery: resolved.web_frame_every,
    frameProfile: resolved.frame_profile ?? '',
    longitudinalProfile: resolved.longitudinal_profile ?? '',
    superstructureMaterial: resolved.superstructure_material ?? null,
    deckConnection: resolved.deck_connection,
    bottomConnection: resolved.bottom_connection,
  };
}

/** Why each default is what it is: shown under the question. */
export function reasons(lengthM: number): Record<keyof WizardAnswers, string> {
  return {
    material:
      'Staal is de gangbare keuze voor rompen van deze lengte; aluminium scheelt gewicht maar vraagt meer verstijving.',
    system:
      lengthM < LONGITUDINAL_FROM_M
        ? `Schepen korter dan ca. ${LONGITUDINAL_FROM_M} m worden meestal dwarsgespant: spanten op elk spant, webspanten ertussen.`
        : `Vanaf ca. ${LONGITUDINAL_FROM_M} m is langsspanten gangbaar: langsspanten dragen de langsscheepse buiging.`,
    frameSpacingMm:
      'Vuistregel 450 + 2 × L mm (L in m), afgerond. Per zone aan te passen in Raster.',
    webFrameEvery:
      'Een webspant om de 3 à 5 spanten is gebruikelijk; vaker bij zware dekbelasting of machinekamer.',
    frameProfile: 'Bulbprofiel (HP) is de standaard voor spanten in staal.',
    longitudinalProfile: 'Langsspanten meestal een maat kleiner dan de spanten.',
    deckConnection:
      'Gewone spanten met een knieplaat aan de dekbalk (MGN 628 deel 4, 4.8.4 en 4.12.1). Doorlopende ring kan, zoals bij een webspant.',
    bottomConnection:
      'Een plaatwrang op elk spant, het spant met een knieplaat op de wrang (MGN 628 deel 4, 4.4.1 en 4.8.4).',
    superstructureMaterial:
      'Bij jachten is een aluminium opbouw op een stalen romp gebruikelijk: lager gewicht en zwaartepunt.',
  };
}

/** The operations that turn the answers into the model. Only what changed is sent. */
export function wizardOps(
  answers: WizardAnswers,
  now: WizardAnswers,
  params: GeneratorParams,
  grid: Grid,
): GridOp[] {
  const ops: GridOp[] = [];
  if (answers.frameSpacingMm !== now.frameSpacingMm)
    for (const z of grid.frames.zones)
      ops.push({ kind: 'set_frame_spacing', zone_id: z.id, spacing_mm: answers.frameSpacingMm });
  const next: GeneratorParams = {
    ...params,
    material: answers.material,
    systems: Object.fromEntries(grid.frames.zones.map((z) => [z.id, answers.system])),
    web_frame_every: answers.webFrameEvery,
    frame_profile: answers.frameProfile || null,
    longitudinal_profile: answers.longitudinalProfile || null,
    superstructure_material: answers.superstructureMaterial,
    deck_connection: answers.deckConnection,
    bottom_connection: answers.bottomConnection,
  };
  const changed =
    answers.material !== now.material ||
    answers.system !== now.system ||
    answers.webFrameEvery !== now.webFrameEvery ||
    answers.frameProfile !== now.frameProfile ||
    answers.longitudinalProfile !== now.longitudinalProfile ||
    answers.superstructureMaterial !== now.superstructureMaterial ||
    answers.deckConnection !== now.deckConnection ||
    answers.bottomConnection !== now.bottomConnection;
  if (changed) ops.push({ kind: 'set_generator_params', params: next });
  return ops;
}

/** First question of the three (ADR 033): what kind of vessel. */
export type VesselType = 'yacht' | 'workboat' | 'inland';

export const VESSEL_TYPES: [VesselType, string][] = [
  ['yacht', 'Jacht'],
  ['workboat', 'Werkschip'],
  ['inland', 'Binnenvaart'],
];

/**
 * Defaults per vessel type. ASSUMPTION (ADR 033): yachts steel hull with aluminium
 * superstructure; workboats and inland vessels all steel; inland vessels have a web frame
 * every 3 frames (heavier cargo decks), the others every 4. Everything stays editable under
 * "Meer instellingen".
 */
export function withVesselType(a: WizardAnswers, type: VesselType): WizardAnswers {
  switch (type) {
    case 'yacht':
      return { ...a, material: 'steel', superstructureMaterial: 'aluminium', webFrameEvery: 4 };
    case 'workboat':
      return { ...a, material: 'steel', superstructureMaterial: null, webFrameEvery: 4 };
    case 'inland':
      return { ...a, material: 'steel', superstructureMaterial: null, webFrameEvery: 3 };
  }
}

/** Best guess of the vessel type behind the current answers. */
export function vesselTypeOf(a: WizardAnswers): VesselType {
  if (a.superstructureMaterial === 'aluminium' || a.material === 'aluminium') return 'yacht';
  return a.webFrameEvery === 3 ? 'inland' : 'workboat';
}
