import type { BlockDivision, Member } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import type { MemberBox } from './place';
import { blockColors, blockWeights, BLOCK_COLORS } from './production';

const blocks = [
  { id: 'B1', name: 'Blok 1', x0_mm: 0, x1_mm: 10000 },
  { id: 'B2', name: 'Blok 2', x0_mm: 10000, x1_mm: 20000 },
] as BlockDivision[];
const m = (id: string, volume: number) =>
  ({ id, name: id, kind: 'frame', material: 'steel', volume_m3: volume }) as unknown as Member;
const box = (x0: number, x1: number): MemberBox => ({ min: [x0, 0, 0], max: [x1, 1, 1] });

describe('blocks', () => {
  it('colours by the block holding the middle and splits weight by length', () => {
    const members = [m('frame', 1), m('long', 1)];
    const boxes = new Map([
      ['frame', box(4000, 4010)],
      ['long', box(5000, 15000)],
    ]);
    expect(blockColors(members, boxes, blocks).get('frame')).toBe(BLOCK_COLORS[0]);
    const w = blockWeights(members, boxes, blocks);
    expect(w[0]).toBeCloseTo(7.85 + 3.925);
    expect(w[1]).toBeCloseTo(3.925);
  });
});
