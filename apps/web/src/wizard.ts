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
  /** Spacing of the longitudinals (y and z), from the grid. */
  longitudinalSpacingMm: number;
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
    longitudinalSpacingMm: grid.longitudinals.y_spacing_mm ?? 0,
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
      'Steel is the usual choice for hulls of this length; aluminium saves weight but needs more stiffening.',
    system:
      lengthM < LONGITUDINAL_FROM_M
        ? `Ships shorter than about ${LONGITUDINAL_FROM_M} m are usually transversely framed: a frame on every frame, web frames in between.`
        : `From about ${LONGITUDINAL_FROM_M} m longitudinal framing is usual: longitudinals carry the hull girder bending.`,
    longitudinalSpacingMm:
      'Longitudinals at about the frame spacing in steel; aluminium yachts often use about 300 mm.',
    frameSpacingMm:
      'Rule of thumb 450 + 2 × L mm (L in m), rounded. Change it per zone under Grid.',
    webFrameEvery:
      'A web frame every 3 to 5 frames is usual; more often under heavy deck loads or in the engine room.',
    frameProfile: 'Bulb flat (HP) is the standard for steel frames.',
    longitudinalProfile: 'Longitudinals are usually one size smaller than the frames.',
    deckConnection:
      'Ordinary frames with a bracket to the deck beam (MGN 628 part 4, 4.8.4 and 4.12.1). A continuous ring is possible, as in a web frame.',
    bottomConnection:
      'A plate floor on every frame, the frame bracketed to the floor (MGN 628 part 4, 4.4.1 and 4.8.4).',
    superstructureMaterial:
      'Yachts usually have an aluminium deckhouse on a steel hull: less weight, lower centre of gravity.',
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
  if (answers.longitudinalSpacingMm !== now.longitudinalSpacingMm)
    ops.push({
      kind: 'set_longitudinal_spacing',
      y_spacing_mm: answers.longitudinalSpacingMm,
      z_spacing_mm: answers.longitudinalSpacingMm,
    });
  // The aluminium longitudinal style (ADR 044) is derived from material + system; its
  // drain holes and scallops are R35 like the reference construction.
  const aluStyle = answers.material === 'aluminium' && answers.system === 'longitudinal';
  const wasAlu = now.material === 'aluminium' && now.system === 'longitudinal';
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
    ...(aluStyle !== wasAlu ? { drain_hole_radius_mm: aluStyle ? 35 : 50 } : {}),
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
export type VesselType = 'yacht' | 'alu_yacht' | 'workboat' | 'inland';

export const VESSEL_TYPES: [VesselType, string][] = [
  ['yacht', 'Yacht'],
  ['alu_yacht', 'Aluminium yacht'],
  ['workboat', 'Workboat'],
  ['inland', 'Inland vessel'],
];

/**
 * Defaults per vessel type. ASSUMPTION (ADR 033): yachts steel hull with aluminium
 * superstructure; workboats and inland vessels all steel; inland vessels have a web frame
 * every 3 frames (heavier cargo decks), the others every 4. Everything stays editable under
 * "More settings". Aluminium yacht (ADR 044): all aluminium, longitudinally framed, stations
 * every 600 mm with a web ring on every second one, longitudinals every 300 mm.
 */
export function withVesselType(a: WizardAnswers, type: VesselType): WizardAnswers {
  switch (type) {
    case 'yacht':
      return { ...a, material: 'steel', superstructureMaterial: 'aluminium', webFrameEvery: 4 };
    case 'alu_yacht':
      return {
        ...a,
        material: 'aluminium',
        superstructureMaterial: null,
        system: 'longitudinal',
        frameSpacingMm: 600,
        longitudinalSpacingMm: 300,
        webFrameEvery: 2,
        frameProfile: '',
        longitudinalProfile: '',
      };
    case 'workboat':
      return { ...a, material: 'steel', superstructureMaterial: null, webFrameEvery: 4 };
    case 'inland':
      return { ...a, material: 'steel', superstructureMaterial: null, webFrameEvery: 3 };
  }
}

/** Best guess of the vessel type behind the current answers. */
export function vesselTypeOf(a: WizardAnswers): VesselType {
  if (a.material === 'aluminium' && a.system === 'longitudinal') return 'alu_yacht';
  if (a.superstructureMaterial === 'aluminium' || a.material === 'aluminium') return 'yacht';
  return a.webFrameEvery === 3 ? 'inland' : 'workboat';
}
