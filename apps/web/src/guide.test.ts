import { describe, expect, it } from 'vitest';
import { hint, steps } from './guide';

describe('steps', () => {
  it('lights up the first step that is not done', () => {
    expect(steps(false, new Set()).map((s) => s.state)).toEqual([
      'current',
      'todo',
      'todo',
      'todo',
    ]);
    expect(steps(true, new Set()).map((s) => s.state)).toEqual(['done', 'current', 'todo', 'todo']);
    expect(steps(true, new Set(['grid', 'structure'])).map((s) => s.state)).toEqual([
      'done',
      'done',
      'done',
      'current',
    ]);
  });
});

describe('hint', () => {
  const base = {
    hasShell: true,
    step: 'edit' as const,
    dialog: null,
    member: null,
    place: null,
    busy: false,
  };
  it('says what to do in the most specific context', () => {
    expect(hint({ ...base, hasShell: false })).toMatch(/Laad een romp/);
    expect(hint({ ...base, step: 'grid' })).toMatch(/Raster/);
    expect(hint({ ...base, member: { name: 'Spant 12', movable: true } })).toMatch(
      /Sleep de pijl om Spant 12/,
    );
    expect(hint({ ...base, place: { kind: 'plate', picking: false } })).toMatch(/plaat moet komen/);
    expect(hint({ ...base, place: { kind: 'plate', picking: true } })).toMatch(/grens/);
  });
});
