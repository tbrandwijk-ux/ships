import type { Member } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import type { Feature } from './features';
import {
  keyFields,
  mergeEdits,
  moveLabel,
  ringOf,
  scrubValue,
  similarTo,
  snapToFrame,
} from './selection';

const m = (o: Partial<Member>) =>
  ({
    profile: null,
    thickness_mm: null,
    web_height_mm: null,
    arm_mm: null,
    frame: null,
    plane: null,
    ...o,
  }) as Member;

describe('keyFields', () => {
  it('shows thickness, height and radius for a web frame', () => {
    expect(
      keyFields(m({ kind: 'web_frame', thickness_mm: 8, web_height_mm: 600, frame: 30 })),
    ).toEqual(['thickness_mm', 'web_height_mm', 'corner_radius_mm']);
  });
  it('shows the profile first for a stiffener, then where it sits', () => {
    expect(
      keyFields(
        m({
          kind: 'longitudinal',
          profile: { designation: 'HP 120x6' } as Member['profile'],
          thickness_mm: 6,
          plane: { axis: 'z', position_mm: 900 } as Member['plane'],
        }),
      ),
    ).toEqual(['profile', 'position_mm']);
  });
  it('shows holes for a floor and the arm for a bracket', () => {
    expect(keyFields(m({ kind: 'floor', thickness_mm: 8, web_height_mm: 500, frame: 4 }))).toEqual([
      'thickness_mm',
      'web_height_mm',
      'hole_diameter_mm',
    ]);
    expect(keyFields(m({ kind: 'bracket', thickness_mm: 8, arm_mm: 300 }))).toEqual([
      'thickness_mm',
      'arm_mm',
    ]);
  });
  it('shows nothing editable for skin plating', () => {
    expect(keyFields(m({ kind: 'shell_plate', thickness_mm: 6 }))).toEqual([]);
  });
});

const f = (seq: number, id: string, detail: string, extra: Partial<Feature> = {}): Feature => ({
  seq,
  label: `Webspant ${id}`,
  detail,
  icon: 'edit',
  ai: false,
  active: true,
  target: { kind: 'member', id },
  ...extra,
});

describe('mergeEdits', () => {
  it('merges consecutive edits of one member into one row', () => {
    const out = mergeEdits(
      [f(1, 'w30', '+250 mm'), f(2, 'w30', '+350 mm'), f(3, 'w22', 'R 800')],
      3,
    );
    expect(out.map((x) => [x.seq, x.detail])).toEqual([
      [2, '2 wijzigingen, laatste +350 mm'],
      [3, 'R 800'],
    ]);
  });
  it('never merges across the rollback bar', () => {
    const out = mergeEdits([f(1, 'w30', 'a'), f(2, 'w30', 'b', { active: false })], 1);
    expect(out.map((x) => x.seq)).toEqual([1, 2]);
  });
  it('keeps other features apart', () => {
    const out = mergeEdits(
      [f(1, 'w30', 'a'), f(2, 'w30', '', { icon: 'delete', target: { kind: 'none' } })],
      2,
    );
    expect(out).toHaveLength(2);
  });
});

describe('similarTo', () => {
  it('finds members of the same kind on the same body', () => {
    const a = m({ id: 'w1', kind: 'web_frame', body: 'hull' });
    const b = m({ id: 'w2', kind: 'web_frame', body: null });
    const c = m({ id: 's1', kind: 'stiffener', body: 'house1' });
    const d = m({ id: 'w3', kind: 'web_frame', body: 'house1' });
    expect(similarTo(a, [a, b, c, d]).map((x) => x.id)).toEqual(['w1', 'w2']);
  });
});

describe('ringOf', () => {
  it('takes every part on the same frame of the same body', () => {
    const fr = m({ id: 'f', kind: 'frame', frame: 12, body: 'hull' });
    const fl = m({ id: 'fl', kind: 'floor', frame: 12 });
    const br = m({ id: 'br', kind: 'bracket', frame: 12 });
    const other = m({ id: 'x', kind: 'floor', frame: 13 });
    const lg = m({ id: 'l', kind: 'longitudinal', frame: 12 });
    expect(ringOf(fl, [fr, fl, br, other, lg]).map((x) => x.id)).toEqual(['fl', 'f', 'br']);
  });
});

describe('dragging', () => {
  const frames = [
    { number: 10, x: 5000 },
    { number: 11, x: 5500 },
  ];
  it('snaps to a frame within 30 mm and labels the place', () => {
    expect(snapToFrame(5520, frames)).toEqual({ frame: 11, offset: 0 });
    expect(snapToFrame(5122, frames)).toEqual({ frame: 10, offset: 120 });
    expect(moveLabel('x', 5122, frames)).toBe('Fr 10 +120 mm');
    expect(moveLabel('x', 4990, frames)).toBe('Fr 10');
    expect(moveLabel('z', 1347, frames)).toBe('z 1350 mm');
  });
  it('turns pixels into sensible steps per field', () => {
    expect(scrubValue('thickness_mm', 8, 12)).toBe(9);
    expect(scrubValue('web_height_mm', 1000, 40)).toBe(1200);
    expect(scrubValue('corner_radius_mm', 0, -50)).toBe(0);
    expect(scrubValue('frame', 30, 45)).toBe(32);
  });
});
