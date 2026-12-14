import { describe, expect, it } from 'vitest';
import { hint, steps } from './guide';

describe('steps', () => {
  it('lights up the first built step that is not done; unbuilt steps are "soon"', () => {
    const st = (shell: boolean, c: string[]) =>
      steps(shell, new Set(c as never[])).map((s) => s.state);
    expect(st(false, [])).toEqual(['current', 'todo', 'todo', 'todo', 'soon', 'soon']);
    expect(st(true, ['grid'])).toEqual(['done', 'done', 'current', 'todo', 'soon', 'soon']);
    expect(st(true, ['grid', 'structure', 'superstructure'])).toEqual([
      'done',
      'done',
      'done',
      'done',
      'soon',
      'soon',
    ]);
  });
});

describe('hint', () => {
  const base = {
    hasShell: true,
    step: null,
    dialog: null,
    member: null,
    place: null,
    busy: false,
  };
  it('says what to do in the most specific context', () => {
    expect(hint({ ...base, hasShell: false })).toMatch(/Laad een romp/);
    expect(hint({ ...base, step: 'grid' })).toMatch(/Opzet/);
    expect(hint({ ...base, busy: true, progress: { done: 120, total: 441 } })).toBe(
      'Constructie wordt gegenereerd: 120 van 441 onderdelen…',
    );
    expect(hint({ ...base, progress: { done: 0, total: 0 } })).toMatch(/voorbereid/);
    expect(hint({ ...base, member: { name: 'Spant 12', movable: true } })).toMatch(
      /Spant 12: .*sleep de pijl/,
    );
    expect(hint({ ...base, place: { kind: 'plate', picking: false } })).toMatch(/plaat moet komen/);
    expect(hint({ ...base, place: { kind: 'plate', picking: true } })).toMatch(/grens/);
  });
});
