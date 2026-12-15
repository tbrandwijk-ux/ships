import type { Member } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { countByKind, kindLabel } from './components/StructureCard';

const m = (id: string, kind: Member['kind']): Member => ({
  id,
  kind,
  name: id,
  material: 'steel',
  zone_id: null,
  frame: null,
  plane: null,
  thickness_mm: null,
  web_height_mm: null,
  profile: null,
  body: null,
  area_m2: null,
  volume_m3: null,
  source: 'generated',
  overridden: [],
  arm_mm: null,
  deck_connection: null,
  bottom_connection: null,
  hole_diameter_mm: null,
  hole_spacing_mm: null,
  corner_radius_mm: null,
  snipe_angle_deg: null,
  snipe_toe_mm: null,
  mesh_key: null,
  cutouts: [],
  marks: [],
});

describe('countByKind', () => {
  it('counts members per kind in display order', () => {
    const counts = countByKind([
      m('frame:1', 'frame'),
      m('bhd:2', 'bulkhead'),
      m('frame:3', 'frame'),
    ]);
    expect(counts).toEqual([
      ['bulkhead', 1],
      ['frame', 2],
    ]);
    expect(kindLabel('web_frame')).toBe('Web frames');
  });
});
