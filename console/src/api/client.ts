import type {
  AnswerBody,
  AnswerResult,
  ApiItem,
  AttentionAnswer,
  Codebase,
  EndBody,
  ForgeSubjects,
  ItemsWindow,
  PackGraph,
  RunActionResult,
} from './types';

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const isAbort = (e: unknown): boolean => e instanceof DOMException && e.name === 'AbortError';
export { isAbort };

function messageOf(data: unknown): string | null {
  if (data && typeof data === 'object') {
    const d = data as Record<string, unknown>;
    for (const k of ['error', 'message']) {
      const v = d[k];
      if (typeof v === 'string' && v) return v;
    }
  }
  return null;
}

interface CallInit {
  method?: 'GET' | 'POST';
  body?: unknown;
  signal?: AbortSignal;
}

async function call<T>(path: string, init: CallInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method: init.method ?? 'GET',
      headers:
        init.body === undefined
          ? { accept: 'application/json' }
          : { accept: 'application/json', 'content-type': 'application/json' },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      // What Archon answers is read each time: a browser's copy would show the factory as it was.
      cache: 'no-store',
      signal: init.signal,
    });
  } catch (e) {
    if (isAbort(e)) throw e;
    throw new ApiError(0, 'Archon does not answer.');
  }
  const text = await res.text();
  let data: unknown = null;
  let readable = true;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      readable = false;
    }
  }
  if (!res.ok) {
    const said = messageOf(data);
    // A gateway error with nothing readable in it comes from whatever stands in front of Archon: Archon itself is not there.
    if (!said && res.status >= 500) throw new ApiError(res.status, 'Archon does not answer.');
    throw new ApiError(res.status, said ?? `Archon refused the request (${res.status}).`);
  }
  // Archon serves its web page for a path it does not know: a page here means the API moved.
  if (!readable) throw new ApiError(res.status, 'Archon answered with something that is not JSON.');
  return data as T;
}

/** An id that goes into a path: never `.` or `..`, which a browser folds away, nor anything outside what Archon's ids hold. */
export function segment(id: string): string {
  if (id === '.' || id === '..' || !/^[\w.:@-]+$/.test(id)) throw new ApiError(0, 'Kalvis will not send this id: it is not one Archon would give.');
  return encodeURIComponent(id);
}

function query(params: Record<string, string | string[] | undefined>): string {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined) continue;
    for (const x of Array.isArray(v) ? v : [v]) s.append(k, x);
  }
  const out = s.toString();
  return out ? `?${out}` : '';
}

const MAX_PAGES = 6;

export interface ItemsRead {
  items: ApiItem[];
  /** True when Archon had more pages than Kalvis reads: some tickets are not shown. */
  more: boolean;
}

/** The items of a project with a run in Archon's default window (the last 30 days on 0.18.0), page after page. */
async function allItems(codebaseId: string, signal?: AbortSignal): Promise<ItemsRead> {
  const items: ApiItem[] = [];
  let after: string | undefined;
  for (let page = 0; page < MAX_PAGES; page++) {
    const res = await call<ItemsWindow>(`/api/items/window${query({ project: codebaseId, after })}`, { signal });
    items.push(...res.items);
    if (!res.next) return { items, more: false };
    after = res.next;
  }
  return { items, more: true };
}

const run = (runId: string, action: 'resume' | 'cancel') =>
  call<RunActionResult>(`/api/workflows/runs/${segment(runId)}/${action}`, { method: 'POST' });

export const api = {
  codebases: (signal?: AbortSignal) => call<Codebase[]>('/api/codebases', { signal }),
  graph: (pack: string, codebaseId: string, signal?: AbortSignal) =>
    call<PackGraph>(`/api/packs/${segment(pack)}/graph${query({ codebaseId })}`, { signal }),
  items: allItems,
  subjects: (codebaseId: string, issues: number[], signal?: AbortSignal) =>
    call<ForgeSubjects>(`/api/forge/subjects${query({ codebaseId, issue: issues.map(String) })}`, { signal }),
  attention: (signal?: AbortSignal) => call<AttentionAnswer>('/api/runs/attention', { signal }),
  answer: (body: AnswerBody) => call<AnswerResult>('/api/attention/answer', { method: 'POST', body }),
  resume: (runId: string) => run(runId, 'resume'),
  cancel: (runId: string) => run(runId, 'cancel'),
  end: (body: EndBody) => call<unknown>('/api/items/ends', { method: 'POST', body }),
};
