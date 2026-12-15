import type {
  AddMember,
  AgentReply,
  Production,
  AgentStatus,
  ApplyTemplate,
  CopyMemberEdits,
  DeleteMember,
  SaveTemplate,
  OverrideKind,
  OverrideMembers,
  OverrideMember,
  Profile,
  RestoreMember,
  GridView,
  MarkProductionReady,
  Operation,
  SetGeneratorParams,
  Structure,
  StructureProgress,
  ResetGrid,
  SetFrameSpacing,
  SetLongitudinalSpacing,
  Shell,
} from '@keel/schema';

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

export type GridOp =
  | SetFrameSpacing
  | SetLongitudinalSpacing
  | ResetGrid
  | SetGeneratorParams
  | OverrideMember
  | OverrideKind
  | OverrideMembers
  | DeleteMember
  | RestoreMember
  | AddMember
  | CopyMemberEdits
  | SaveTemplate
  | ApplyTemplate
  | MarkProductionReady;

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === 'string') detail = body.detail;
      else if (Array.isArray(body.detail)) detail = 'Invalid value';
    } catch {
      // keep status text
    }
    throw new ApiError(detail);
  }
  return (await res.json()) as T;
}

/** Plate splitting and block division of the current state (ADR 041). */
export async function fetchProduction(
  shellId: string,
  fetchImpl: typeof fetch = fetch,
): Promise<Production> {
  return json<Production>(await fetchImpl(`/api/shells/${shellId}/production`));
}

export async function fetchGrid(
  shellId: string,
  fetchImpl: typeof fetch = fetch,
): Promise<GridView> {
  return json<GridView>(await fetchImpl(`/api/shells/${shellId}/grid`));
}

export async function applyOperation(
  shellId: string,
  op: GridOp,
  fetchImpl: typeof fetch = fetch,
): Promise<GridView> {
  return json<GridView>(
    await fetchImpl(`/api/shells/${shellId}/operations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(op),
    }),
  );
}

/** The demo hull, or null when the service has none configured. */
export async function fetchDemoShell(fetchImpl: typeof fetch = fetch): Promise<Shell | null> {
  const res = await fetchImpl('/api/demo');
  if (res.status === 404) return null;
  return json<Shell>(res);
}

export interface StructurePolling {
  /** Called on every 202 answer: the structure is still being generated. */
  onProgress?: (p: StructureProgress) => void;
  /** Pause between polls, ms. */
  intervalMs?: number;
  /** Network failures tolerated in a row (e.g. the demo machine is starting). */
  retries?: number;
  sleep?: (ms: number) => Promise<void>;
}

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** The current structure. The server answers 202 with progress while it generates (ADR 028);
 * this keeps asking until the structure is there, so no single request runs long. */
export async function fetchStructure(
  shellId: string,
  fetchImpl: typeof fetch = fetch,
  polling: StructurePolling = {},
): Promise<Structure> {
  const { onProgress, intervalMs = 1000, retries = 3, sleep = wait } = polling;
  let failures = 0;
  for (;;) {
    let res: Response;
    try {
      res = await fetchImpl(`/api/shells/${shellId}/structure`);
    } catch (e) {
      if (++failures > retries) throw e;
      await sleep(intervalMs * 2 ** failures);
      continue;
    }
    failures = 0;
    if (res.status !== 202) return json<Structure>(res);
    onProgress?.((await res.json()) as StructureProgress);
    await sleep(intervalMs);
  }
}

export async function undo(shellId: string, fetchImpl: typeof fetch = fetch): Promise<GridView> {
  return json<GridView>(await fetchImpl(`/api/shells/${shellId}/undo`, { method: 'POST' }));
}

export async function redo(shellId: string, fetchImpl: typeof fetch = fetch): Promise<GridView> {
  return json<GridView>(await fetchImpl(`/api/shells/${shellId}/redo`, { method: 'POST' }));
}

/** The operation log: the model's feature history (ADR 018). */
export async function fetchOperations(
  shellId: string,
  fetchImpl: typeof fetch = fetch,
): Promise<Operation[]> {
  return json<Operation[]>(await fetchImpl(`/api/shells/${shellId}/operations`));
}

/** Move the rollback bar to just after entry `seq` (0 = before every feature). */
export async function rollback(
  shellId: string,
  seq: number,
  fetchImpl: typeof fetch = fetch,
): Promise<GridView> {
  return json<GridView>(
    await fetchImpl(`/api/shells/${shellId}/rollback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seq }),
    }),
  );
}

export async function fetchProfiles(fetchImpl: typeof fetch = fetch): Promise<Profile[]> {
  return json<Profile[]>(await fetchImpl('/api/profiles'));
}

export async function fetchAgentStatus(fetchImpl: typeof fetch = fetch): Promise<AgentStatus> {
  return json<AgentStatus>(await fetchImpl('/api/agent'));
}

/** Ask the design agent; its edits land in the operation log like manual ones. */
export async function askAgent(
  shellId: string,
  prompt: string,
  fetchImpl: typeof fetch = fetch,
  /** Selected member ids: what "deze" in the prompt means (ADR 035). */
  selection: string[] = [],
): Promise<AgentReply> {
  return json<AgentReply>(
    await fetchImpl(`/api/shells/${shellId}/agent`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt, selection }),
    }),
  );
}
