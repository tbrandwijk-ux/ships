import type { Member } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import type { Feature } from './features';
import { keyFields, mergeEdits, similarTo } from './selection';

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
