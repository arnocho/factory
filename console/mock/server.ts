// A made-up factory for `npm run dev:mock`: it answers the same paths as Archon, from memory, on this machine only.
// It exists to try every screen and every action without touching a real factory. It is never part of a build.
import type { IncomingMessage, ServerResponse } from 'node:http';
import type { Plugin } from 'vite';
import type { ApiItem, ApiRun, Ask, AttentionList, Codebase, ForgeSubjects } from '../src/api/types.ts';
import type { GraphInput, TicketState } from '../src/model/flow.ts';

const PACK = 'acme.software-factory';
const P = 'acme/software-factory';
const full = (stage: string): string => `${P}:${stage}`;

const GROUPS: [kind: string, stages: [id: string, label: string][]][] = [
  ['intake', [['order', 'Order'], ['triage', 'Triage'], ['link', 'Link']]],
  ['build', [['plan', 'Plan'], ['stage-build', 'Build']]],
  ['check', [['stage-check', 'Review'], ['stage-host', 'Run it']]],
  ['merge', [['landgate', 'Land gate'], ['land', 'Land'], ['close', 'Drop or reshape']]],
];
const MAIN = ['order', 'triage', 'link', 'plan', 'stage-build', 'stage-check', 'stage-host', 'landgate'];

/** Only what Kalvis reads of a pack: its groups, its stages and the arrows between them. */
const graph: GraphInput = {
  groups: GROUPS.map(([kind, stages]) => ({ kind, stages: stages.map(([id]) => id) })),
  stages: GROUPS.flatMap(([, stages]) => stages.map(([id, label]) => ({ name: full(id), display: { label, short: label } }))),
  arrows: [
    ...MAIN.slice(0, -1).map((s, i) => ({ from: { stage: full(s) }, to: full(MAIN[i + 1] as string), active: true })),
    { from: { stage: full('landgate') }, to: full('land'), active: true },
    { from: { stage: full('stage-check') }, to: full('stage-build'), active: true },
    { from: { stage: full('land') }, to: full('stage-build'), active: true },
    { from: { stage: full('landgate') }, to: full('stage-build'), active: true },
    { from: { stage: full('close') }, to: full('link'), active: true },
  ],
};

interface MockProject {
  id: string;
  name: string;
}
const PROJECTS: MockProject[] = [
  { id: 'mock-palette', name: 'acme/palette-lab' },
  { id: 'mock-docs', name: 'acme/docs-site' },
];

interface Step {
  stage: string;
  at: number;
  end: number | null;
  status: ApiRun['status'];
  outcome: string | null;
}
interface MockTicket {
  project: string;
  n: number;
  title: string;
  state: TicketState;
  steps: Step[];
  ask: boolean;
  /** Something Archon holds for a person that is no question: here, a usage limit. */
  limit?: boolean;
  mergedAt: number | null;
  ended: string | null;
  /** When it was ended; a ticket ended before the made-up factory started has none. */
  endedAt?: number;
  answers: { at: number; question: string; decision: string; text: string }[];
  files: number;
}

const MIN = 60_000;
const start = Date.now();
let seq = 0;

function ticket(project: string, n: number, title: string, through: string[], state: TicketState, agoMin: number, extra: Partial<MockTicket> = {}): MockTicket {
  const t0 = start - agoMin * MIN;
  const steps = through.map((stage, i): Step => {
    const last = i === through.length - 1;
    const at = t0 + i * 3 * MIN;
    if (!last || state === 'done' || state === 'resting' || state === 'queued') return { stage, at, end: at + 2 * MIN + 14_000, status: 'completed', outcome: 'ok' };
    const status: ApiRun['status'] = state === 'failed' ? 'failed' : state === 'stopped' ? 'cancelled' : state === 'waiting' ? 'paused' : 'running';
    return { stage, at, end: status === 'failed' || status === 'cancelled' ? at + 90_000 : null, status, outcome: null };
  });
  return { project, n, title, state, steps, ask: false, mergedAt: null, ended: null, answers: [], files: through.includes('stage-build') ? 3 + (n % 9) : 0, ...extra };
}

const ALL = [...MAIN, 'land'];
/** The made-up factory as it is when it starts. */
const seed = (): MockTicket[] => {
  const list = [
  ticket('mock-palette', 23, 'Dark mode for the palette page', ['order'], 'running', 4),
  ticket('mock-palette', 22, 'Copy a colour with one click', ['order', 'triage', 'link'], 'queued', 21),
  ticket('mock-palette', 20, 'Share a palette by link', ['order', 'triage', 'link'], 'running', 16),
  ticket('mock-palette', 21, 'Export a palette as CSS variables', MAIN.slice(0, 5), 'running', 38),
  ticket('mock-palette', 19, 'Keep the last palette after a reload, even when the browser was closed in between', MAIN.slice(0, 4), 'failed', 95),
  ticket('mock-palette', 17, 'Contrast badge on each swatch', [...MAIN.slice(0, 6), 'stage-build', 'stage-check'], 'running', 70),
  ticket('mock-palette', 18, 'Sort swatches by hue', MAIN, 'waiting', 52, { ask: true }),
  ticket('mock-docs', 9, 'Announce a merge in the team channel', ALL, 'done', 60 * 5, { mergedAt: start - 60 * 4.4 * MIN }),
  ticket('mock-palette', 16, 'Rename a palette', ALL, 'done', 60 * 26, { mergedAt: start - 60 * 25.2 * MIN }),
  ticket('mock-palette', 15, 'Undo the last colour change', ALL, 'done', 60 * 50, { mergedAt: start - 60 * 49 * MIN }),
  ticket('mock-docs', 8, 'Search box on every page', ALL, 'done', 60 * 75, { mergedAt: start - 60 * 74 * MIN }),
  ticket('mock-palette', 14, 'Keyboard shortcuts for the swatch grid', ALL, 'done', 60 * 99, { mergedAt: start - 60 * 98 * MIN }),
  ticket('mock-palette', 13, 'Import a palette from an image', ALL, 'done', 60 * 120, { mergedAt: start - 60 * 119 * MIN }),
  ticket('mock-docs', 7, 'Old idea, dropped', ['order', 'triage', 'close'], 'done', 60 * 30, { ended: 'dropped' }),
  ticket('mock-docs', 11, 'Table of contents on long pages', MAIN.slice(0, 6), 'stopped', 180),
  ticket('mock-docs', 12, 'Link checker for the whole site', MAIN.slice(0, 5), 'waiting', 33, { limit: true }),
  ];
  list[6]?.answers.push({ at: start - 40 * MIN, question: 'Two ways to sort: by hue, or by hue then lightness?', decision: 'other', text: 'Hue then lightness.' });
  return list;
};
const tickets: MockTicket[] = seed();

const runId = (t: MockTicket, i: number): string => `run-${t.project}-${t.n}-${i}`;
const refOf = (t: MockTicket): string => `ask-${t.project}-${t.n}-${t.steps.length}`;
const iso = (ms: number): string => new Date(ms).toISOString();
const projectOf = (t: MockTicket): MockProject => PROJECTS.find((p) => p.id === t.project) as MockProject;

/** The stage a ticket goes to after the last one it ran. */
const nextOf = (t: MockTicket): string => MAIN[MAIN.indexOf(t.steps.at(-1)?.stage ?? 'order') + 1] ?? 'landgate';

function toItem(t: MockTicket): ApiItem {
  const project = projectOf(t);
  const runs = t.steps.map(
    (s, i): ApiRun => ({
      id: runId(t, i),
      workflow: full(s.stage),
      pack: { key: PACK, workflow: s.stage },
      status: s.status,
      outcome: s.outcome,
      startedAt: iso(s.at),
      completedAt: s.end === null ? null : iso(s.end),
      cause: null,
      spend: { usd: null, inputTokens: 38_000 + i * 1700, outputTokens: 2400 },
      changeSize: { base: 'b'.repeat(40), commit: 'c'.repeat(40), files: MAIN.indexOf(s.stage) >= 4 || s.stage === 'land' ? t.files : 0, added: t.files * 12, removed: t.files * 4 },
      hasResult: s.status === 'completed',
      resultCommit: null,
      awaitingExecution: null,
      heldBehind: null,
      operatorPause: null,
      startLimit: null,
    }),
  );
  const queued = t.state === 'queued';
  const lastRun = runs.at(-1);
  // Only the fields Kalvis reads carry made-up values; the others are empty, as Archon sends them for a plain ticket.
  return {
    item: { id: `item-${t.project}-${t.n}`, projectKey: project.name, key: `issue-${t.n}`, title: null },
    standing: { runId: queued ? null : (lastRun?.id ?? null), state: t.state, pack: PACK },
    runs,
    queued: queued
      ? [{ requestId: `req-${t.n}`, workflow: full(nextOf(t)), resource: null, hostId: null, queuedAt: iso(start - 6 * MIN), ahead: 1, blockedBy: null, heldBehind: null, waitsForRunLimit: false }]
      : [],
    merged: t.mergedAt === null ? null : { change: `https://github.com/${project.name}/pull/${t.n + 100}`, commit: 'd'.repeat(40), at: iso(t.mergedAt), recordedAt: iso(t.mergedAt), via: 'land', fromRun: { runId: lastRun?.id ?? '', nodePath: 'land' } },
    ended: t.ended === null ? null : { kind: 'ended', id: `end-${t.n}`, reason: t.ended, at: iso(t.endedAt ?? start - 60 * 29 * MIN), via: 'console', by: null, fromRun: null },
    answers: t.answers.map((a, i) => ({
      kind: 'ask',
      ref: `answered-${t.n}-${i}`,
      at: iso(a.at),
      question: a.question,
      answer: { decision: a.decision, text: a.text },
      chosen: { id: a.decision, does: '' },
      via: 'console',
      by: null,
      withdrawn: false,
    })),
    questions: [],
    waits: [],
    links: [],
    landing: null,
    priority: { own: null, inheritedFrom: [] },
    workOrder: null,
    dependsOn: [],
    runLimit: null,
    degraded: null,
    hold: null,
    held: [],
    skipped: [],
    startLimits: [],
  } as unknown as ApiItem;
}

function toAsk(t: MockTicket): Ask {
  const project = projectOf(t);
  return {
    kind: 'attention',
    ref: refOf(t),
    project: { key: project.name, codebaseId: project.id, name: project.name },
    item: { id: `item-${t.project}-${t.n}`, projectKey: project.name, key: `issue-${t.n}`, title: null },
    priority: null,
    revision: 1,
    labels: [],
    pausedAt: iso(start - 12 * MIN),
    run: { id: runId(t, t.steps.length - 1), workflow: full('landgate'), parentRunId: null, fanOut: null, context: null, node: 'Land gate', occurrence: 'gate-1' },
    message:
      'The change sorts swatches by hue, then by lightness. Review found nothing to fix and the app starts.\n\nIt touches the shared colour helper, which two other pages use. May it land?',
    form: 'select',
    options: [
      { id: 'land', label: 'Merge it', does: 'The change is merged into the branch everyone builds on.' },
      { id: 'send-back', label: 'Send it back', does: 'The same builder carries on with what you say.' },
      { id: 'drop', label: 'Drop it', does: 'The change is closed without being merged.' },
    ],
    other: true,
    recommendation: { option: 'land', why: 'Small change, tests green, the two other pages render the same.', confidence: 'high' },
  } as unknown as Ask;
}

function toLimit(t: MockTicket): AttentionList['items'][number] {
  const project = projectOf(t);
  return {
    kind: 'usage_limit',
    ref: `limit-${t.project}-${t.n}`,
    project: { key: project.name, codebaseId: project.id, name: project.name },
    item: { id: `item-${t.project}-${t.n}`, projectKey: project.name, key: `issue-${t.n}`, title: null },
    priority: null,
    revision: 1,
    labels: [],
    pausedAt: iso(start - 20 * MIN),
    run: { id: runId(t, t.steps.length - 1), workflow: full(t.steps.at(-1)?.stage ?? 'order'), parentRunId: null, fanOut: null, context: null },
    resetAt: iso(start + 95 * MIN),
    provider: 'made-up provider',
  } as unknown as AttentionList['items'][number];
}

// The factory at work: every few seconds one running ticket moves on, until it reaches the land gate and asks.
const listeners = new Set<ServerResponse>();
const MAX_LISTENERS = 20;
function changed(): void {
  seq++;
  for (const res of listeners) res.write(`data: ${JSON.stringify({ type: 'attention', cursor: `mock:${seq}`, needs: 'look' })}\nid: mock:${seq}\n\n`);
}
function finish(t: MockTicket, status: ApiRun['status'], outcome: string | null): void {
  const last = t.steps.at(-1);
  if (!last) return;
  last.end = Date.now();
  last.status = status;
  last.outcome = outcome;
}
function begin(t: MockTicket, next: string, state: TicketState = 'running'): void {
  t.steps.push({ stage: next, at: Date.now(), end: null, status: state === 'waiting' ? 'paused' : 'running', outcome: null });
  t.state = state;
  if (next === 'stage-build' && t.files === 0) t.files = 4;
}
function advance(t: MockTicket, next: string, state: TicketState = 'running'): void {
  finish(t, 'completed', 'ok');
  begin(t, next, state);
}
/** As on the real factory: between two runs nothing runs on a ticket for a few seconds, and Archon reads it at rest. */
const GAP_MS = 2600;
let turn = 0;
/** True once a check asked the made-up factory to stop moving by itself. */
let held = false;
/** One step of work: on the ticket given, else on the running tickets in turn. */
function work(pick?: MockTicket): void {
  const running = tickets.filter((t) => t.state === 'running');
  const t = pick ?? running[turn++ % Math.max(1, running.length)];
  if (!t || t.state !== 'running') return;
  const at = t.steps.at(-1)?.stage ?? 'order';
  if (at === 'land') {
    finish(t, 'completed', 'landed');
    t.state = 'done';
    t.mergedAt = Date.now();
  } else {
    const next = MAIN[MAIN.indexOf(at) + 1] ?? 'landgate';
    finish(t, 'completed', 'ok');
    t.state = 'resting';
    setTimeout(() => {
      // Somebody may have closed it meanwhile.
      if (t.state !== 'resting' || t.ended !== null) return;
      begin(t, next, next === 'landgate' ? 'waiting' : 'running');
      if (next === 'landgate') t.ask = true;
      changed();
    }, GAP_MS);
  }
  changed();
}

function send(res: ServerResponse, status: number, body: unknown): void {
  res.statusCode = status;
  res.setHeader('content-type', 'application/json');
  res.end(JSON.stringify(body));
}
function readBody(req: IncomingMessage): Promise<Record<string, unknown>> {
  return new Promise((resolve) => {
    let raw = '';
    req.on('data', (chunk: Buffer) => {
      raw += chunk.toString('utf8');
      if (raw.length > 100_000) req.destroy();
    });
    req.on('end', () => {
      try {
        const data: unknown = JSON.parse(raw || '{}');
        resolve(data && typeof data === 'object' ? (data as Record<string, unknown>) : {});
      } catch {
        resolve({});
      }
    });
    // A request cut short (too long, or dropped) still gets an answer to its handler.
    req.on('close', () => resolve({}));
    req.on('error', () => resolve({}));
  });
}
const asked = new Set<number>();
/** Why the made-up factory could not use an answer it first took, by the question's ref. */
const refusals: Record<string, string> = {};
const byRun = (id: string): MockTicket | undefined => tickets.find((t) => t.steps.some((_, i) => runId(t, i) === id));

async function handle(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const url = new URL(req.url ?? '/', 'http://mock');
  const path = url.pathname;
  const get = req.method === 'GET';
  const post = req.method === 'POST';

  if (get && path === '/api/codebases') {
    const now = iso(start);
    const codebases = PROJECTS.map((p) => ({
      id: p.id,
      name: p.name,
      repository_url: `https://github.com/${p.name}.git`,
      default_cwd: '/workspace',
      default_branch: 'main',
      ai_assistant_type: null,
      kind: 'repo',
      commands: {},
      created_at: now,
      updated_at: now,
      item_packs: [PACK],
    })) as unknown as Codebase[];
    return send(res, 200, codebases);
  }
  if (get && path === '/api/observing') {
    return send(res, 200, {
      sources: [{ source: 'github-mock', everySeconds: 60, labels: PROJECTS.map((p) => ({ bindingId: p.id, label: 'factory', repo: { host: 'github.com', path: p.name } })), unserved: [] }],
      lastPass: null,
      lastPassUnreadable: null,
    });
  }
  if (get && path === `/api/packs/${PACK}/graph`) return send(res, 200, graph);
  if (get && path === '/api/items/window') {
    const project = url.searchParams.get('project');
    return send(res, 200, { window: { since: iso(start - 30 * 24 * 60 * MIN), until: iso(Date.now()) }, items: tickets.filter((t) => t.project === project).map(toItem), next: null, totals: null });
  }
  if (get && path === '/api/forge/subjects') {
    const project = PROJECTS.find((p) => p.id === url.searchParams.get('codebaseId'));
    const wanted = new Set(url.searchParams.getAll('issue').map(Number));
    const subjects: ForgeSubjects = {
      issues: tickets
        .filter((t) => t.project === project?.id && wanted.has(t.n))
        .map((t) => {
          // The forge is slow for one issue: its title comes at the second asking.
          const pending = t.n === 23 && !asked.has(t.n);
          asked.add(t.n);
          return { number: t.n, title: pending ? null : t.title, state: t.mergedAt ? ('closed' as const) : ('open' as const), url: `https://github.com/${project?.name}/issues/${t.n}`, pending };
        }),
      changes: [],
    };
    return send(res, 200, subjects);
  }
  if (get && path === '/api/runs/attention') {
    const items = [...tickets.filter((t) => t.ask).map(toAsk), ...tickets.filter((t) => t.limit).map(toLimit)];
    const list = { runs: [], items, answerRefusals: refusals } as unknown as AttentionList;
    return send(res, 200, list);
  }
  if (get && path === '/api/runs/attention/stream') {
    if (listeners.size >= MAX_LISTENERS) return send(res, 503, { error: 'The made-up factory has too many listeners.' });
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', connection: 'keep-alive' });
    res.write(`data: ${JSON.stringify({ type: 'ready', cursor: `mock:${seq}`, needs: 'nothing' })}\nid: mock:${seq}\n\n`);
    listeners.add(res);
    req.on('close', () => listeners.delete(res));
    return;
  }

  if (post && path === '/api/attention/answer') {
    const body = await readBody(req);
    const t = tickets.find((x) => x.ask && refOf(x) === body.ref);
    if (!t) return send(res, 409, { error: 'This question is no longer open.' });
    const text = typeof body.text === 'string' ? body.text : '';
    // To see how a refusal looks: the made-up factory refuses any answer whose words are exactly "refuse".
    if (text === 'refuse') return send(res, 409, { error: 'The made-up factory refused this answer, as asked.' });
    // And to see an answer that is taken, then cannot be used: the words "later". The question stays open, with the reason.
    if (text === 'later') {
      refusals[refOf(t)] = 'the made-up factory could not use it, as asked.';
      changed();
      return send(res, 200, { ref: body.ref, action: 'answer', nothingStarted: true });
    }
    delete refusals[refOf(t)];
    const first: unknown = Array.isArray(body.choose) ? body.choose[0] : undefined;
    const choose = typeof first === 'string' ? first : 'other';
    t.answers.push({ at: Date.now(), question: 'May it land?', decision: choose, text });
    t.ask = false;
    if (choose === 'land') advance(t, 'land');
    else if (choose === 'drop') {
      finish(t, 'completed', 'dropped');
      t.state = 'done';
      t.ended = 'dropped';
      t.endedAt = Date.now();
    } else advance(t, 'stage-build');
    changed();
    return send(res, 200, { ref: body.ref, action: 'answer', continues: choose !== 'drop' });
  }
  const runAction = /^\/api\/workflows\/runs\/([^/]+)\/(resume|cancel)$/.exec(path);
  if (post && runAction) {
    const t = byRun(decodeURIComponent(runAction[1] as string));
    const last = t?.steps.at(-1);
    if (!t || !last) return send(res, 404, { error: 'No such run.' });
    if (runAction[2] === 'resume') {
      if (t.state !== 'failed') return send(res, 409, { error: 'Only a failed run can be run again.' });
      t.steps.push({ stage: last.stage, at: Date.now(), end: null, status: 'running', outcome: null });
      t.state = 'running';
    } else {
      if (t.state !== 'running' && t.state !== 'waiting') return send(res, 409, { error: 'No live owner answered; the run was not changed.' });
      finish(t, 'cancelled', null);
      // As Archon reads it: a run that was cancelled leaves the ticket at rest, not stopped by the engine.
      t.state = 'resting';
      t.ask = false;
      t.limit = false;
    }
    changed();
    return send(res, 200, { success: true, message: 'ok' });
  }
  if (post && path === '/api/items/ends') {
    const body = await readBody(req);
    const t = tickets.find((x) => projectOf(x).name === body.project && `issue-${x.n}` === body.key);
    if (!t) return send(res, 404, { error: 'No such item.' });
    // As Archon does: nothing ends while a run, a queued start or an open question holds the item.
    if (t.ask) return send(res, 409, { error: 'An open question holds this item. Answer it first.', blocker: { kind: 'open_ask', ref: refOf(t) } });
    if (t.state === 'running' || t.state === 'waiting') return send(res, 409, { error: 'A run is in progress on this item. Stop it first.', blocker: { kind: 'run', runId: runId(t, t.steps.length - 1), status: t.state === 'running' ? 'running' : 'paused' } });
    if (t.state === 'queued') return send(res, 409, { error: 'A start waits in the queue for this item.', blocker: { kind: 'queued_start', requestId: `req-${t.n}` } });
    t.state = 'resting';
    t.ask = false;
    t.ended = typeof body.reason === 'string' ? body.reason : 'closed';
    t.endedAt = Date.now();
    changed();
    return send(res, 201, { kind: 'ended', id: `end-${t.n}`, reason: t.ended, at: iso(Date.now()), via: 'console', by: null, fromRun: null });
  }
  // Hooks of the made-up factory only, for the checks: back to the start with its clock stopped, the clock on again,
  // one step of work right now, a new ticket.
  if (post && path === '/api/mock/hold') {
    // Back to the first state, and no move of its own from now on: a check then starts from the same factory each time.
    tickets.splice(0, tickets.length, ...seed());
    asked.clear();
    for (const ref of Object.keys(refusals)) delete refusals[ref];
    turn = 0;
    held = true;
    changed();
    return send(res, 200, { ok: true });
  }
  if (post && path === '/api/mock/release') {
    held = false;
    return send(res, 200, { ok: true });
  }
  if (post && path === '/api/mock/work') {
    const n = Number(url.searchParams.get('n'));
    const t = tickets.find((x) => x.n === n);
    if (!t || t.state !== 'running') return send(res, 409, { error: 'No running ticket has this number.' });
    work(t);
    return send(res, 200, { ok: true, at: t.steps.at(-1)?.stage });
  }
  if (post && path === '/api/mock/new') {
    const n = Math.max(...tickets.map((t) => t.n)) + 1;
    tickets.unshift(ticket('mock-palette', n, 'A ticket that just came in', ['order'], 'running', (start - Date.now()) / MIN));
    changed();
    return send(res, 200, { ok: true, n });
  }
  return send(res, 404, { error: `The made-up factory has no ${req.method ?? ''} ${path}.` });
}

export function mockApi(): Plugin {
  return {
    name: 'kalvis-mock-api',
    configureServer(server) {
      const timer = setInterval(() => {
        if (!held) work();
      }, 9000);
      server.httpServer?.on('close', () => clearInterval(timer));
      server.middlewares.use((req, res, next) => {
        if (!req.url?.startsWith('/api')) return next();
        handle(req, res).catch(() => send(res, 500, { error: 'The made-up factory tripped.' }));
      });
    },
  };
}
