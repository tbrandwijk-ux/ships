import { describe, expect, it } from 'vitest';
import { ApiError, askAgent } from './api';

describe('askAgent', () => {
  it('posts the prompt and returns the reply', async () => {
    let sent: { url: string; body: unknown } | null = null;
    const fake = (async (url: string, init?: RequestInit) => {
      sent = { url, body: JSON.parse(String(init?.body)) };
      return new Response(JSON.stringify({ reply: 'Klaar.', operations: [], steps: [] }));
    }) as typeof fetch;
    const reply = await askAgent('abc', 'maak deze HP 140x7', fake, ['frame:10']);
    expect(sent).toEqual({
      url: '/api/shells/abc/agent',
      body: { prompt: 'maak deze HP 140x7', selection: ['frame:10'] },
    });
    expect(reply.reply).toBe('Klaar.');
  });

  it('surfaces a missing model as an error', async () => {
    const fake = (async () =>
      new Response(JSON.stringify({ detail: 'No language model configured.' }), {
        status: 503,
      })) as typeof fetch;
    await expect(askAgent('abc', 'hoi', fake)).rejects.toThrow(ApiError);
  });
});
