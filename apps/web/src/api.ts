import type { Shell } from '@keel/schema';

export class ApiError extends Error {}

/** Upload a STEP/IGES file to the geometry service. */
export async function uploadShell(file: File, fetchImpl: typeof fetch = fetch): Promise<Shell> {
  const body = new FormData();
  body.append('file', file, file.name);
  const res = await fetchImpl('/api/shells', { method: 'POST', body });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const json = (await res.json()) as { detail?: unknown };
      if (typeof json.detail === 'string') detail = json.detail;
    } catch {
      // keep status text
    }
    throw new ApiError(detail);
  }
  return (await res.json()) as Shell;
}

/** The demo hull, or null when the service has none configured. */
export async function fetchDemoShell(fetchImpl: typeof fetch = fetch): Promise<Shell | null> {
  const res = await fetchImpl('/api/demo');
  if (res.status === 404) return null;
  if (!res.ok) throw new ApiError(`${res.status} ${res.statusText}`);
  return (await res.json()) as Shell;
}
