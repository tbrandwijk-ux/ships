import type { Member } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { copyTargets, family } from './copy';

const m = (id: string, kind: Member['kind'], frame: number) =>
  ({ id, kind, frame }) as unknown as Member;

describe('copyTargets', () => {
  it('keeps to the same family and frame range', () => {
    expect(family('bkt:bottom:32')).toBe('bkt:bottom');
    const all = [
      m('bkt:bottom:30', 'bracket', 30),
      m('bkt:bottom:31', 'bracket', 31),
      m('bkt:deck:31', 'bracket', 31),
      m('bkt:bottom:34', 'bracket', 34),
      m('floor:31', 'floor', 31),
    ];
    expect(copyTargets(all[0], all, 33, 30)).toEqual(['bkt:bottom:31']);
  });
});
