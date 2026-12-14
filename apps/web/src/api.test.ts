import type { Structure, StructureProgress } from '@keel/schema';
import { describe, expect, it } from 'vitest';
import { fetchStructure } from './api';

const ready = { shell_id: 's', members: [] } as unknown as Structure;

function reply(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  });
}

describe('fetchStructure', () => {
  it('polls while the server answers 202 and reports progress', async () => {
    const answers = [
      reply(202, { status: 'generating', done: 0, total: 0 }),
      reply(202, { status: 'generating', done: 120, total: 441 }),
      reply(200, ready),
    ];
    const seen: StructureProgress[] = [];
    const s = await fetchStructure('s', (() => Promise.resolve(answers.shift()!)) as typeof fetch, {
      onProgress: (p) => seen.push(p),
      sleep: () => Promise.resolve(),
    });
    expect(s).toEqual(ready);
    expect(seen.map((p) => p.done)).toEqual([0, 120]);
  });

  it('retries a few network failures, then gives up', async () => {
    let calls = 0;
    const flaky = (() => {
      calls += 1;
      return calls < 3
        ? Promise.reject(new TypeError('Failed to fetch'))
        : Promise.resolve(reply(200, ready));
    }) as typeof fetch;
    await expect(fetchStructure('s', flaky, { sleep: () => Promise.resolve() })).resolves.toEqual(
      ready,
    );

    const down = (() => Promise.reject(new TypeError('Failed to fetch'))) as typeof fetch;
    await expect(
      fetchStructure('s', down, { retries: 2, sleep: () => Promise.resolve() }),
    ).rejects.toThrow('Failed to fetch');
  });
});
