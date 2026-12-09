import type { GridLine, GridLineKind } from '@keel/schema';

/**
 * Turn polylines (flat mm lists) into one Float32Array of line-segment pairs in metres,
 * per line style, ready for THREE.LineSegments.
 */
export type LineStyle = 'frame' | 'boundary' | 'longitudinal';

export function styleOf(line: Pick<GridLine, 'kind' | 'zone_boundary'>): LineStyle {
  if (line.kind === ('frame' satisfies GridLineKind))
    return line.zone_boundary ? 'boundary' : 'frame';
  return 'longitudinal';
}

export function toSegments(lines: GridLine[]): Record<LineStyle, Float32Array> {
  const buckets: Record<LineStyle, number[]> = { frame: [], boundary: [], longitudinal: [] };
  for (const line of lines) {
    const out = buckets[styleOf(line)];
    for (const p of line.polylines) {
      for (let i = 0; i + 5 < p.length; i += 3) {
        out.push(p[i] / 1000, p[i + 1] / 1000, p[i + 2] / 1000);
        out.push(p[i + 3] / 1000, p[i + 4] / 1000, p[i + 5] / 1000);
      }
    }
  }
  return {
    frame: new Float32Array(buckets.frame),
    boundary: new Float32Array(buckets.boundary),
    longitudinal: new Float32Array(buckets.longitudinal),
  };
}
