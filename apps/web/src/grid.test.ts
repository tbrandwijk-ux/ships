import { describe, expect, it } from 'vitest';
import { styleOf, toSegments } from './grid';

describe('toSegments', () => {
  it('converts polylines in mm to segment pairs in metres, per style', () => {
    const s = toSegments([
      {
        kind: 'frame',
        label: 'Fr 1',
        position_mm: 1000,
        zone_boundary: false,
        polylines: [[1000, 0, 0, 1000, 1000, 0, 1000, 1000, 1000]],
      },
      { kind: 'waterline', label: 'z 1', position_mm: 1, zone_boundary: false, polylines: [] },
    ]);
    expect(Array.from(s.frame)).toEqual([1, 0, 0, 1, 1, 0, 1, 1, 0, 1, 1, 1]);
    expect(s.boundary.length).toBe(0);
    expect(s.longitudinal.length).toBe(0);
  });

  it('marks zone boundaries', () => {
    expect(styleOf({ kind: 'frame', zone_boundary: true })).toBe('boundary');
    expect(styleOf({ kind: 'buttock', zone_boundary: false })).toBe('longitudinal');
  });
});
