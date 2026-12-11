import type { GeneratorParams, Grid, Material, StructuralSystem } from '@keel/schema';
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
  };
  const changed =
    answers.material !== now.material ||
    answers.system !== now.system ||
    answers.webFrameEvery !== now.webFrameEvery ||
    answers.frameProfile !== now.frameProfile ||
    answers.longitudinalProfile !== now.longitudinalProfile ||
    answers.superstructureMaterial !== now.superstructureMaterial;
  if (changed) ops.push({ kind: 'set_generator_params', params: next });
  return ops;
}
