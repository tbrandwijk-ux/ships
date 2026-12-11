import type { Member, Operation } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { toFeatures, visibleMembers } from './features';

function op(seq: number, kind: string, params: Record<string, unknown>, extra = {}): Operation {
  return {
    id: String(seq),
    seq,
    author: 'human',
    kind,
    params,
    prompt: null,
    created_at: '2026-12-11T09:00:00Z',
    active: true,
    discarded: false,
    ...extra,
  } as Operation;
}

const web = { id: 'web:22', name: 'Webspant 22 +120', kind: 'web_frame' } as Member;

describe('toFeatures', () => {
  it('turns the operation log into readable features', () => {
    const f = toFeatures(
      [
        op(1, 'set_frame_spacing', { zone_id: 'mid', spacing_mm: 600 }),
        op(2, 'override_member', { member_id: 'web:22', changes: { offset_mm: 120, frame: null } }),
        op(3, 'add_member', { member_kind: 'bulkhead', frame: 40, member_id: 'manual:3' }),
        op(
          4,
          'add_member',
          { member_kind: 'longitudinal', axis: 'z', position_mm: 900 },
          { author: 'ai', active: false },
        ),
      ],
      [web],
    );
    expect(f.map((x) => [x.label, x.detail])).toEqual([
      ['Spantafstand', 'mid 600 mm'],
      ['Webspant 22', '+120 mm'],
      ['Plaat', 'spant 40'],
      ['Verstijver', 'z 900 mm'],
    ]);
    expect(f[1].target).toEqual({ kind: 'member', id: 'web:22' });
    expect(f[3].ai && !f[3].active).toBe(true);
  });

  it('leaves out entries replaced by a later operation', () => {
    const f = toFeatures(
      [op(1, 'reset_grid', {}, { discarded: true, active: false }), op(2, 'reset_grid', {})],
      [],
    );
    expect(f.map((x) => x.seq)).toEqual([2]);
  });
});

describe('visibleMembers', () => {
  it('hides single members and whole kinds', () => {
    const ms = [
      web,
      { id: 'fr:1', kind: 'frame' } as Member,
      { id: 'fr:2', kind: 'frame' } as Member,
    ];
    expect(visibleMembers(ms, new Set(['fr:1']), new Set()).map((m) => m.id)).toEqual([
      'web:22',
      'fr:2',
    ]);
    expect(visibleMembers(ms, new Set(), new Set(['frame'])).map((m) => m.id)).toEqual(['web:22']);
  });
});
