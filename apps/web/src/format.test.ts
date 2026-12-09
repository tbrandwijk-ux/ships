import { describe, expect, it } from 'vitest';
import { fetchDemoShell, uploadShell } from './api';
import { mainDimensions } from './format';

describe('mainDimensions', () => {
  it('converts mm bbox to metres', () => {
    const d = mainDimensions({
      min: { x: 0, y: -5000, z: 0 },
      max: { x: 100000, y: 5000, z: 6250 },
    });
    expect(d).toEqual({ length: 100, beam: 10, depth: 6.25 });
  });
});

describe('uploadShell', () => {
  it('surfaces the service error detail', async () => {
    const fakeFetch = (async () =>
      new Response(JSON.stringify({ detail: 'Unsupported file type' }), {
        status: 415,
      })) as typeof fetch;
    await expect(uploadShell(new File(['x'], 'a.3dm'), fakeFetch)).rejects.toThrow(
      'Unsupported file type',
    );
  });
});

describe('fetchDemoShell', () => {
  it('returns null when the service has no demo hull', async () => {
    const fakeFetch = (async () => new Response('{}', { status: 404 })) as typeof fetch;
    await expect(fetchDemoShell(fakeFetch)).resolves.toBeNull();
  });
});
