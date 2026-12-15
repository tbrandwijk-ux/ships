import type { AddMember, Member, Operation, Production, Structure } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import {
  detailCounts,
  frameTicks,
  memberOnFrame,
  mirrorOp,
  placedBy,
  readiness,
  sketchCutout,
  sketchPlate,
  toolForKey,
} from './workbench';

const m = (o: Partial<Member>) =>
  ({
    id: 'x',
    kind: 'frame',
    name: 'x',
    frame: null,
    plane: null,
    body: 'hull',
    marks: [],
    cutouts: [],
    volume_m3: 0.1,
    ...o,
  }) as unknown as Member;

const add: AddMember = {
  kind: 'add_member',
  member_kind: 'bulkhead',
  member_id: null,
  frame: 20,
  axis: null,
  position_mm: null,
  thickness_mm: 8,
  web_height_mm: null,
  profile: null,
  from_frame: null,
  to_frame: null,
  y_min_mm: 500,
  y_max_mm: 2000,
  z_min_mm: 0,
  z_max_mm: 1500,
  bound_refs: {},
};

describe('tools', () => {
  it('maps shortcuts per workbench', () => {
    expect(toolForKey('structure', 'b')).toBe('bulkhead');
    expect(toolForKey('structure', 'K')).toBe('sketch');
    expect(toolForKey('structure', 'Backspace')).toBe('delete');
    expect(toolForKey('detail', 'b')).toBeNull();
    expect(toolForKey('detail', 'k')).toBe('sketch');
  });
});

describe('sketch', () => {
  it('turns a drag into a centred rectangle snapped to 10 mm', () => {
    expect(sketchCutout({ u: 1003, v: 498 }, { u: 1604, v: 902 }, 'rect', 50)).toEqual({
      u_mm: 1300,
      v_mm: 700,
      width_mm: 600,
      height_mm: 400,
      radius_mm: 50,
    });
  });
  it('makes a circle around the first corner', () => {
    expect(sketchCutout({ u: 0, v: 0 }, { u: 150, v: 40 }, 'circle')).toEqual({
      u_mm: 0,
      v_mm: 0,
      width_mm: 300,
      height_mm: 300,
      radius_mm: 150,
    });
  });
  it('ignores a click without a drag', () => {
    expect(sketchCutout({ u: 0, v: 0 }, { u: 3, v: 2 }, 'rect')).toBeNull();
  });
  it('makes a plate filling the rectangle', () => {
    const c = sketchCutout({ u: 0, v: 0 }, { u: 600, v: 400 }, 'rect')!;
    const p = sketchPlate(12, c, 6);
    expect([p.frame, p.y_min_mm, p.y_max_mm, p.z_min_mm, p.z_max_mm]).toEqual([12, 0, 600, 0, 400]);
  });
});

describe('mirror', () => {
  it('flips the y bounds of a transverse plate', () => {
    const r = mirrorOp(add)!;
    expect([r.y_min_mm, r.y_max_mm, r.frame]).toEqual([-2000, -500, 20]);
  });
  it('flips a longitudinal plane', () => {
    expect(mirrorOp({ ...add, axis: 'y', frame: null, position_mm: 1200 })!.position_mm).toBe(
      -1200,
    );
  });
  it('does nothing on the centre line', () => {
    expect(mirrorOp({ ...add, y_min_mm: -800, y_max_mm: 800 })).toBeNull();
    expect(mirrorOp({ ...add, axis: 'y', position_mm: 0 })).toBeNull();
  });
  it('finds the operation that placed a member', () => {
    const ops = [{ seq: 7, kind: 'add_member', params: add }] as unknown as Operation[];
    expect(placedBy('manual:7', ops)?.frame).toBe(20);
    expect(placedBy('frame:7', ops)).toBeNull();
  });
});

describe('frame ruler', () => {
  const members = [
    m({ id: 'b', kind: 'bulkhead', frame: 2, plane: { axis: 'x', position_mm: 1000 } }),
    m({ id: 'w', kind: 'web_frame', frame: 3, plane: { axis: 'x', position_mm: 1500 } }),
    m({ id: 'f', kind: 'frame', frame: 3, plane: { axis: 'x', position_mm: 1500 } }),
  ];
  it('marks web frames and bulkheads', () => {
    const frames = [1, 2, 3].map((n) => ({ number: n, x: n * 500, zone_id: 'mid' }));
    expect(frameTicks(frames, members).map((t) => t.kind)).toEqual(['frame', 'bulkhead', 'web']);
  });
  it('selects the strongest member on a frame', () => {
    expect(memberOnFrame(3, members)?.id).toBe('w');
    expect(memberOnFrame(9, members)).toBeNull();
  });
});

describe('detail and readiness', () => {
  it('counts details per kind', () => {
    const c = detailCounts([
      m({
        marks: [
          { kind: 'slot', x_mm: 0, y_mm: 0, z_mm: 0 },
          { kind: 'slot', x_mm: 0, y_mm: 1, z_mm: 0 },
          { kind: 'drain', x_mm: 0, y_mm: 0, z_mm: 0 },
        ],
      }),
    ]);
    expect([c.slot, c.drain, c.collar]).toEqual([2, 1, 0]);
  });
  it('offers fixes for open slots and oversize plates', () => {
    const structure = {
      members: [m({})],
      issues: [],
      open_penetrations: 4,
    } as unknown as Structure;
    const production = {
      oversize: ['K-3'],
      plates: [],
      blocks: [{ id: 'B1' }],
    } as unknown as Production;
    const checks = readiness(structure, production);
    expect(checks.filter((c) => !c.ok).map((c) => c.fix)).toEqual(['collars', 'split']);
    const clean = readiness(
      { ...structure, open_penetrations: 0 },
      { ...production, oversize: [] },
    );
    expect(clean.every((c) => c.ok)).toBe(true);
  });
});
