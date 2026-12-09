import type { BoundingBox } from '@keel/schema';

/** Main dimensions in metres from a bounding box in millimetres (ship axes). */
export function mainDimensions(bbox: BoundingBox): { length: number; beam: number; depth: number } {
  return {
    length: (bbox.max.x - bbox.min.x) / 1000,
    beam: (bbox.max.y - bbox.min.y) / 1000,
    depth: (bbox.max.z - bbox.min.z) / 1000,
  };
}

export function metres(value: number): string {
  return `${value.toLocaleString('nl-NL', { maximumFractionDigits: 2 })} m`;
}

/** Dutch number formatting with a fixed number of decimals. */
export function formatNumber(value: number, digits = 1): string {
  return value.toLocaleString('nl-NL', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}
