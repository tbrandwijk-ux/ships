import type { Member } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { modelStatus, tonnes } from './status';

const m = (id: string, kind: string, material: string, volume: number | null) =>
  ({ id, name: id, kind, material, volume_m3: volume }) as unknown as Member;

describe('modelStatus', () => {
  it('adds up the weight per material and flags members without a solid', () => {
    const s = modelStatus(
      [
        m('a', 'frame', 'steel', 1),
        m('b', 'wall_plate', 'aluminium', 2),
        m('c', 'frame', 'steel', null),
      ],
      [{ severity: 'info', code: 'x', message: 'ok' }],
    );
    expect(s.weightT).toBeCloseTo(7.85 + 5.4);
    expect(s.byKind[0]).toEqual(['frame', 7.85]);
    expect(s.ok).toBe(true);
    expect(s.problems).toHaveLength(1);
    expect(s.problems[0]!.text).toMatch(/1 onderdeel\/onderdelen zonder volume/);
  });
  it('is not ok with an error from the skin model', () => {
    const s = modelStatus([], [{ severity: 'error', code: 'open_shell', message: 'Romp is open' }]);
    expect(s.ok).toBe(false);
    expect(tonnes(13.25)).toBe('13,3 t');
  });
});
