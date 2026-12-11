import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError, segment } from './client';
import { within } from './live';

const answers = (...list: { status?: number; body: string }[]) => {
  const fetch = vi.fn(async (_path: string, _init?: RequestInit) => {
    const next = list.shift();
    if (!next) throw new Error('no more answers');
    return new Response(next.body, { status: next.status ?? 200 });
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
};
const json = (v: unknown) => JSON.stringify(v);

afterEach(() => vi.unstubAllGlobals());

describe('the API client', () => {
  it('reads the items page after page and says nothing is missing when the last page comes', async () => {
    const fetch = answers({ body: json({ items: [{ a: 1 }], next: 'c2' }) }, { body: json({ items: [{ a: 2 }], next: null }) });
    const read = await api.items('cb 1');
    expect(read.items).toHaveLength(2);
    expect(read.more).toBe(false);
    expect(fetch.mock.calls.map((c) => c[0])).toEqual(['/api/items/window?project=cb+1', '/api/items/window?project=cb+1&after=c2']);
  });
  it('says so when Archon has more pages than it reads', async () => {
    answers(...Array.from({ length: 6 }, (_, i) => ({ body: json({ items: [{ a: i }], next: `c${i}` }) })));
    const read = await api.items('cb1');
    expect(read.items).toHaveLength(6);
    expect(read.more).toBe(true);
  });
  it('takes an empty answer as a success', async () => {
    answers({ status: 201, body: '' });
    await expect(api.end({ project: 'acme/p', key: 'issue-1', reason: 'done' })).resolves.toBeNull();
  });
  it("gives Archon's own words when it refuses", async () => {
    answers({ status: 409, body: json({ error: 'A run still works on this item' }) });
    await expect(api.cancel('run-1')).rejects.toThrow('A run still works on this item');
  });
  it('says Archon does not answer when what stands in front of it fails without a word', async () => {
    answers({ status: 502, body: '' });
    await expect(api.attention()).rejects.toThrow('Archon does not answer.');
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('network'))));
    await expect(api.attention()).rejects.toThrow('Archon does not answer.');
  });
  it('refuses a page served where JSON was due', async () => {
    answers({ body: '<!doctype html><html></html>' });
    await expect(api.codebases()).rejects.toBeInstanceOf(ApiError);
  });
  it('posts an answer as JSON', async () => {
    const fetch = answers({ body: json({ ref: 'a1', action: 'answer', continues: true }) });
    await api.answer({ ref: 'a1', choose: ['land'] });
    const init = fetch.mock.calls[0]?.[1];
    expect(init?.method).toBe('POST');
    expect(init?.body).toBe('{"ref":"a1","choose":["land"]}');
  });
  it('never puts in a path an id a browser would fold away or that Archon would not give', async () => {
    const fetch = answers();
    for (const id of ['.', '..', '', 'a/b', '../x', 'a b', 'a?b', 'a#b', '%2e%2e']) {
      expect(() => segment(id)).toThrow(ApiError);
      await expect(Promise.resolve().then(() => api.cancel(id))).rejects.toBeInstanceOf(ApiError);
    }
    expect(fetch).not.toHaveBeenCalled();
    expect(segment('acme.software-factory')).toBe('acme.software-factory');
    expect(segment('0f3c9a2e-11aa-4c7e-9b1d-2f6f5f3f8a10')).toBe('0f3c9a2e-11aa-4c7e-9b1d-2f6f5f3f8a10');
    expect(segment('sql:3223')).toBe('sql%3A3223');
  });
});

describe('within', () => {
  const never = (signal: AbortSignal) =>
    new Promise<never>((_, reject) => signal.addEventListener('abort', () => reject(new DOMException('stopped', 'AbortError'))));

  it('hands back what the call answers in time', async () => {
    await expect(within(1000, new AbortController().signal, async () => 'read')).resolves.toBe('read');
  });
  it('gives up a call that lasts too long, as an unanswered one', async () => {
    const outer = new AbortController();
    const failure = await within(20, outer.signal, never).catch((e: unknown) => e);
    expect(failure).toBeInstanceOf(ApiError);
    expect((failure as ApiError).message).toBe('Archon takes too long to answer.');
  });
  it('lets a stop from outside stay a stop', async () => {
    const outer = new AbortController();
    const pending = within(1000, outer.signal, never).catch((e: unknown) => e);
    outer.abort();
    const failure = await pending;
    expect(failure).toBeInstanceOf(DOMException);
    expect((failure as DOMException).name).toBe('AbortError');
  });
  it('does not start waiting on a call when the page is already gone', async () => {
    const outer = new AbortController();
    outer.abort();
    const failure = await within(1000, outer.signal, async (signal) => {
      if (signal.aborted) throw new DOMException('stopped', 'AbortError');
      return 'read';
    }).catch((e: unknown) => e);
    expect((failure as DOMException).name).toBe('AbortError');
  });
});
