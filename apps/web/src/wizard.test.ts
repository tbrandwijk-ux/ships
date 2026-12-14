import type { GeneratorParams, Grid } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { currentAnswers, vesselTypeOf, withVesselType, wizardOps } from './wizard';

const grid = {
  frames: {
    zones: [
      { id: 'aft', name: 'Achter', from_frame: 0, to_frame: 10, frame_spacing_mm: 550 },
      { id: 'mid', name: 'Midden', from_frame: 10, to_frame: 60, frame_spacing_mm: 550 },
    ],
  },
} as unknown as Grid;
const resolved = {
  material: 'steel',
  systems: { aft: 'transverse', mid: 'transverse' },
  web_frame_every: 4,
  frame_profile: 'HP 160x8',
  longitudinal_profile: 'HP 120x7',
  superstructure_material: null,
} as unknown as GeneratorParams;

describe('wizard', () => {
  it('reads the current answers from the model', () => {
    expect(currentAnswers(resolved, grid)).toMatchObject({
      system: 'transverse',
      frameSpacingMm: 550,
      frameProfile: 'HP 160x8',
    });
  });

  it('sends only what changed', () => {
    const now = currentAnswers(resolved, grid);
    expect(wizardOps(now, now, resolved, grid)).toEqual([]);
    const ops = wizardOps(
      { ...now, frameSpacingMm: 600, superstructureMaterial: 'aluminium' },
      now,
      resolved,
      grid,
    );
    expect(ops.map((o) => o.kind)).toEqual([
      'set_frame_spacing',
      'set_frame_spacing',
      'set_generator_params',
    ]);
  });

  it('vessel type presets set material and web frame interval, and read back', () => {
    const a = currentAnswers(resolved, grid);
    const yacht = withVesselType(a, 'yacht');
    expect(yacht.superstructureMaterial).toBe('aluminium');
    expect(vesselTypeOf(yacht)).toBe('yacht');
    const inland = withVesselType(yacht, 'inland');
    expect(inland).toMatchObject({
      material: 'steel',
      superstructureMaterial: null,
      webFrameEvery: 3,
    });
    expect(vesselTypeOf(inland)).toBe('inland');
    expect(vesselTypeOf(withVesselType(a, 'workboat'))).toBe('workboat');
  });
});
