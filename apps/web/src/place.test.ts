import { describe, expect, it } from 'vitest';
import { EMPTY_FORM, pickPosition, placeLabel, toAddMember, withRef } from './place';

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
