import { describe, expect, it } from 'vitest';
import type { Member } from '@keel/schema';
import {
  EMPTY_FORM,
  pickPosition,
  positionDim,
  placeLabel,
  previewAt,
  toAddMember,
  withPreview,
  withRef,
  type MemberBox,
} from './place';

const frames = [
  { number: 10, x: 4500, zone_id: 'mid' },
  { number: 11, x: 5000, zone_id: 'mid' },
];

describe('toAddMember', () => {
  it('places a plate on a frame as a transverse bulkhead', () => {
    const op = toAddMember({ ...EMPTY_FORM, position: '11', thickness: '8', zMax: '2500' });
    expect(op).toMatchObject({
      kind: 'add_member',
      member_kind: 'bulkhead',
      frame: 11,
      axis: null,
      thickness_mm: 8,
      z_max_mm: 2500,
      from_frame: null,
    });
  });

  it('places a bounded platform and a longitudinal stiffener', () => {
    const platform = toAddMember({
      ...EMPTY_FORM,
      axis: 'z',
      position: '2400',
      fromFrame: '10',
      toFrame: '20',
      zMax: '9999', // not a bound on a z plane: dropped
    });
    expect(platform).toMatchObject({
      member_kind: 'bulkhead',
      axis: 'z',
      position_mm: 2400,
      from_frame: 10,
      to_frame: 20,
      z_max_mm: null,
    });
    const long = toAddMember({
      ...EMPTY_FORM,
      kind: 'stiffener',
      axis: 'y',
      position: '1300',
      profile: 'HP 140x7',
      thickness: '12',
    });
    expect(long).toMatchObject({
      member_kind: 'longitudinal',
      profile: 'HP 140x7',
      thickness_mm: null,
    });
  });

  it('says what is missing', () => {
    expect(toAddMember(EMPTY_FORM)).toBe('Kies een spant.');
    expect(toAddMember({ ...EMPTY_FORM, axis: 'y' })).toBe('Kies een positie.');
    expect(toAddMember({ ...EMPTY_FORM, position: '10', thickness: 'x' })).toBe(
      'Een waarde is geen getal.',
    );
  });
});

describe('pickPosition', () => {
  it('snaps to the nearest frame on x and to 10 mm otherwise', () => {
    expect(pickPosition({ x: 4800, y: 1234, z: 0 }, 'x', frames)).toBe('11');
    expect(pickPosition({ x: 4800, y: 1234, z: 0 }, 'y', frames)).toBe('1230');
    expect(pickPosition({ x: 0, y: 0, z: 2456 }, 'z', frames)).toBe('2460');
  });
});

describe('placeLabel', () => {
  it('names plates and stiffeners per plane', () => {
    expect(placeLabel('plate', 'z')).toBe('Platform');
    expect(placeLabel('stiffener', 'x')).toBe('Spant');
  });
});

describe('bounds from other members', () => {
  const platform = {
    id: 'manual:3',
    name: 'Platform z 2400',
    kind: 'bulkhead',
    plane: { axis: 'z', position_mm: 2400 },
  } as unknown as import('@keel/schema').Member;
  const frame = {
    id: 'frame:12',
    name: 'Spant Fr 12',
    kind: 'frame',
    plane: { axis: 'x', position_mm: 6000 },
  } as unknown as import('@keel/schema').Member;

  it('takes a picked member on the right plane as a bound', () => {
    const form = { ...EMPTY_FORM, axis: 'y' as const, position: '1000', picking: 'z_max' as const };
    const next = withRef(form, [frame, platform], ['frame:12', 'manual:3']);
    expect(typeof next).not.toBe('string');
    if (typeof next === 'string') return;
    expect(next.picking).toBeNull();
    expect(toAddMember(next)).toMatchObject({ bound_refs: { z_max: 'manual:3' } });
  });

  it('refuses a member on another plane', () => {
    const form = { ...EMPTY_FORM, axis: 'y' as const, picking: 'from_frame' as const };
    expect(withRef(form, [platform], ['manual:3'])).toMatch(/niet op een dwars/);
    expect(withRef(form, [platform], [])).toBe('Klik op een onderdeel.');
  });
});

describe('previewAt (click-to-add)', () => {
  const hull = { min: [0, -4000, 0], max: [50000, 4000, 6000] } as {
    min: [number, number, number];
    max: [number, number, number];
  };
  const member = (id: string, axis: 'x' | 'y' | 'z', pos: number, kind = 'bulkhead') =>
    ({ id, name: id, kind, plane: { axis, position_mm: pos } }) as unknown as Member;
  const members = [
    member('aft', 'x', 4000),
    member('fwd', 'x', 9000),
    member('far', 'x', 20000),
    member('deck', 'z', 3000),
    member('frame', 'x', 5000, 'frame'),
  ];
  const boxes = new Map<string, MemberBox>([
    ['aft', { min: [4000, -4000, 0], max: [4010, 4000, 6000] }],
    ['fwd', { min: [9000, -4000, 0], max: [9010, 4000, 6000] }],
    ['far', { min: [20000, -4000, 0], max: [20010, 4000, 6000] }],
    // A platform only between x 4000 and 9000.
    ['deck', { min: [4000, -4000, 3000], max: [9000, 4000, 3010] }],
    ['frame', { min: [5000, -4000, 0], max: [5010, 4000, 6000] }],
  ]);

  it('runs a platform to the nearest bulkheads on either side, snapped to 10 mm', () => {
    const pv = previewAt(
      { x: 6000, y: 0, z: 1504 },
      { ...EMPTY_FORM, axis: 'z' },
      frames,
      members,
      boxes,
      hull,
    )!;
    expect(pv.position).toBe('1500');
    expect(pv.refs).toEqual({
      from_frame: { id: 'aft', name: 'aft' },
      to_frame: { id: 'fwd', name: 'fwd' },
    });
    expect(pv.min).toEqual([4000, -4000, 1500]);
    expect(pv.max).toEqual([9000, 4000, 1500]);
    expect(pv.label).toMatch(/Platform z = 1\.500 mm · tot aft, fwd/);
  });

  it('bounds a bulkhead by a platform only where the platform reaches', () => {
    const at = (x: number) =>
      previewAt(
        { x, y: 0, z: 1000 },
        EMPTY_FORM,
        [
          { number: 12, x: 6000, zone_id: 'mid' },
          { number: 30, x: 15000, zone_id: 'mid' },
        ],
        members,
        boxes,
        hull,
      )!;
    expect(at(6000).refs).toEqual({ z_max: { id: 'deck', name: 'deck' } });
    expect(at(15000).refs).toEqual({});
    expect(at(15000).label).toMatch(/Schot Fr 30 · tot de romp/);
  });

  it('keeps bounds the user set and gives the form to place', () => {
    const form = {
      ...EMPTY_FORM,
      axis: 'z' as const,
      refs: { to_frame: { id: 'far', name: 'far' } },
    };
    const pv = previewAt({ x: 6000, y: 0, z: 1500 }, form, frames, members, boxes, hull)!;
    expect(pv.refs.to_frame?.id).toBe('far');
    const op = toAddMember(withPreview(form, pv));
    expect(op).toMatchObject({
      axis: 'z',
      position_mm: 1500,
      bound_refs: { from_frame: 'aft', to_frame: 'far' },
    });
  });
});

describe('positionDim', () => {
  const box: MemberBox = { min: [14000, -3000, 200], max: [14010, 3000, 4000] };
  it('measures a frame member from frame 0 along its foot', () => {
    const d = positionDim(
      { id: 'web:26', frame: 26, plane: { axis: 'x', position_mm: 14300 } } as unknown as Member,
      box,
    )!;
    expect(d).toMatchObject({ field: 'frame', value: 26, from: [0, 0, 200], to: [14300, 0, 200] });
    expect(d.text).toBe('Fr 26 · 14.300 mm');
  });
  it('measures a platform from the baseline', () => {
    const d = positionDim(
      { id: 'manual:1', plane: { axis: 'z', position_mm: 1970 } } as unknown as Member,
      { min: [4000, -3000, 1970], max: [9000, 3000, 1980] },
    )!;
    expect(d).toMatchObject({ field: 'position_mm', value: 1970, to: [6500, 0, 1970] });
    expect(d.text).toBe('1.970 mm boven basis');
  });
});
