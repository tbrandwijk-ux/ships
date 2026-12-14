import type { BlockDivision, Member } from '@keel/schema';
import type { MemberBox } from './place';
import { modelStatus } from './status';

/** Block colours (ADR 041): calm, distinct, repeating after eight. */
export const BLOCK_COLORS = [
  '#5b8fd1',
  '#e0a33b',
  '#6bb38a',
  '#c9707d',
  '#8a7cc8',
  '#4fb3bf',
  '#b9a05a',
  '#d98b5f',
];

/** The block a member belongs to: the one holding the middle of its box. */
export function blockOf(box: MemberBox, blocks: BlockDivision[]): number {
  const x = (box.min[0] + box.max[0]) / 2;
  const i = blocks.findIndex((b) => b.x0_mm <= x && x < b.x1_mm);
  return i >= 0 ? i : x < (blocks[0]?.x0_mm ?? 0) ? 0 : blocks.length - 1;
}

export function blockColors(
  members: Member[],
  boxes: ReadonlyMap<string, MemberBox>,
  blocks: BlockDivision[],
): Map<string, string> {
  const out = new Map<string, string>();
  for (const m of members) {
    const box = boxes.get(m.id);
    if (box) out.set(m.id, BLOCK_COLORS[blockOf(box, blocks) % BLOCK_COLORS.length]!);
  }
  return out;
}

/**
 * Steel weight per block, tonnes: each member's weight split over the blocks by how much
 * of its length lies in each (a longitudinal through three blocks counts in all three).
 */
export function blockWeights(
  members: Member[],
  boxes: ReadonlyMap<string, MemberBox>,
  blocks: BlockDivision[],
): number[] {
  const out = blocks.map(() => 0);
  for (const m of members) {
    const box = boxes.get(m.id);
    if (!box) continue;
    const t = modelStatus([m], []).weightT;
    const [x0, x1] = [box.min[0], box.max[0]];
    const len = x1 - x0;
    if (len < 1) {
      out[blockOf(box, blocks)]! += t;
      continue;
    }
    blocks.forEach((b, i) => {
      const lo = i === 0 ? -Infinity : b.x0_mm;
      const hi = i === blocks.length - 1 ? Infinity : b.x1_mm;
      const part = Math.max(0, Math.min(x1, hi) - Math.max(x0, lo));
      out[i]! += (t * part) / len;
    });
  }
  return out;
}
