import type { GeneratorParams, Grid } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { currentAnswers, wizardOps } from './wizard';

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
});
