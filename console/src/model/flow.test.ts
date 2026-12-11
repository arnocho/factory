import { describe, expect, it } from 'vitest';
import type { AttentionItem } from '../api/types';
import {
  asksYou,
  backKey,
  flowStats,
  issueNumber,
  matches,
  mergePacks,
  movesBetween,
  needsYou,
  progress,
  readPack,
  sameStage,
  ticketsOf,
  toTicket,
  type GraphInput,
  type ItemInput,
  type Pack,
  type TicketState,
} from './flow';
import { ago, landing, newIssueUrl, safeUrl, tokens, took } from './format';

const P = 'acme/pack';
const graph: GraphInput = {
  groups: [
    { kind: 'intake', stages: ['order', 'triage'] },
    { kind: 'build', stages: ['plan', 'stage-build'] },
    { kind: 'check', stages: ['stage-check'] },
    { kind: 'merge', stages: ['landgate', 'land', 'close'] },
    { kind: 'something-new', stages: ['mystery'] },
  ],
  stages: [
    { name: `${P}:order`, display: { label: 'Order', short: 'Orders' } },
    { name: `${P}:triage`, display: { label: 'Triage' } },
    { name: `${P}:plan`, display: { label: 'Plan' } },
    { name: `${P}:stage-build`, display: { label: 'Build' } },
    { name: `${P}:stage-check`, display: { label: 'Checks' } },
    { name: `${P}:landgate`, display: { label: 'Land gate' } },
    { name: `${P}:land`, display: null },
    { name: `${P}:close`, display: { label: 'Drop or reshape' } },
    { name: `${P}:mystery`, display: { label: 'Mystery' } },
    { name: `${P}:review`, display: null },
  ],
  arrows: [
    { from: { stage: `${P}:triage` }, to: `${P}:plan`, active: true },
    { from: { stage: `${P}:stage-check` }, to: `${P}:stage-build`, active: true },
    { from: { stage: `${P}:stage-check` }, to: `${P}:plan`, active: true },
    { from: { stage: `${P}:land` }, to: `${P}:stage-build`, active: true },
    { from: { stage: `${P}:close` }, to: `${P}:triage`, active: false },
  ],
};
const pack: Pack = readPack(graph);
const codebase = { id: 'cb1', name: 'acme/palette', repository_url: 'https://github.com/acme/palette' };
/** Only what the model reads of what Archon holds for a person. */
const held = (kind: string, ref: string): AttentionItem => ({ kind, ref }) as unknown as AttentionItem;

let n = 0;
const run = (stage: string, startedAt: string, extra: Partial<ItemInput['runs'][number]> = {}): ItemInput['runs'][number] => ({
  id: `r${++n}`,
  workflow: `${P}:${stage}`,
  status: 'completed',
  outcome: null,
  startedAt,
  completedAt: startedAt,
  spend: { inputTokens: 1000, outputTokens: 500 },
  changeSize: { files: 0 },
  ...extra,
});
const item = (key: string, state: TicketState, runs: ItemInput['runs'], extra: Partial<ItemInput> = {}): ItemInput => ({
  item: { key, title: null },
  standing: { runId: runs.at(-1)?.id ?? null, state },
  runs,
  queued: [],
  answers: [],
  merged: null,
  ended: null,
  ...extra,
});
const ticket = (i: ItemInput, asks: AttentionItem[] = []) => toTicket(codebase, i, pack, undefined, asks);

describe('readPack', () => {
  it('keeps the stages of the four known groups, in their declared order', () => {
    expect([...pack.stages.values()].map((s) => `${s.column}:${s.id}:${s.order}`)).toEqual([
      'intake:order:0',
      'intake:triage:1',
      'build:plan:0',
      'build:stage-build:1',
      'check:stage-check:0',
      'merge:landgate:0',
      'merge:land:1',
      'merge:close:2',
    ]);
  });
  it('falls back to the stage name when the pack gives it no label', () => {
    expect(pack.stages.get(`${P}:land`)?.label).toBe('land');
    expect(pack.stages.get(`${P}:order`)?.hint).toBe('Orders');
  });
  it('lists each way back once, active arrows only, shortest hop first', () => {
    expect(pack.backs).toEqual([
      { from: 'check', to: 'build' },
      { from: 'merge', to: 'build' },
    ]);
  });
});

describe('toTicket', () => {
  it('puts a running ticket on the card of its standing run', () => {
    const t = ticket(item('issue-21', 'running', [run('order', '2026-01-01T10:00:00Z'), run('stage-build', '2026-01-01T10:05:00Z', { status: 'running', completedAt: null })]));
    expect(t.column).toBe('build');
    expect(t.stage?.label).toBe('Build');
    expect(t.label).toBe('#21');
    expect(t.project).toBe('palette');
    expect(t.uid).toBe('cb1:issue-21');
  });
  it('puts a merged ticket on the last card, even while a later check runs', () => {
    const t = ticket(
      item('issue-16', 'running', [run('land', '2026-01-01T10:00:00Z'), run('landgate', '2026-01-01T10:02:00Z', { status: 'running' })], {
        merged: { change: 'https://github.com/acme/palette/pull/17', at: '2026-01-01T10:01:00Z' },
      }),
    );
    expect(t.column).toBe('merged');
    expect(t.changeUrl).toBe('https://github.com/acme/palette/pull/17');
  });
  it('takes a ticket off the flow once it rests or is done with nothing merged', () => {
    expect(ticket(item('issue-7', 'done', [run('close', '2026-01-01T10:00:00Z')], { ended: { reason: 'dropped' } })).column).toBeNull();
    expect(ticket(item('issue-8', 'resting', [run('triage', '2026-01-01T10:00:00Z')])).column).toBeNull();
  });
  it('keeps a failed or stopped ticket on its card', () => {
    expect(ticket(item('issue-3', 'failed', [run('stage-check', '2026-01-01T10:00:00Z', { status: 'failed' })])).column).toBe('check');
    expect(ticket(item('issue-4', 'stopped', [run('plan', '2026-01-01T10:00:00Z')])).column).toBe('build');
  });
  it('places a ticket that only waits in the queue by the stage it queues for, else on the first card', () => {
    const queued = item('issue-19', 'queued', [], { queued: [{ workflow: `${P}:stage-build`, queuedAt: '2026-01-01T09:00:00Z' }] });
    expect(ticket(queued).column).toBe('build');
    expect(ticket(item('issue-20', 'queued', [], { queued: [{ workflow: null, queuedAt: '2026-01-01T09:00:00Z' }] })).column).toBe('intake');
  });
  it('ignores helper workflows when it looks for the stage, but still lists them', () => {
    const t = ticket(item('issue-5', 'running', [run('stage-check', '2026-01-01T10:00:00Z'), run('review', '2026-01-01T10:01:00Z', { status: 'running' })]));
    expect(t.column).toBe('check');
    expect(t.runs.map((r) => r.name)).toEqual(['Checks', 'review']);
  });
  it('adds up tokens and keeps the largest change size', () => {
    const t = ticket(item('issue-9', 'running', [run('plan', '2026-01-01T10:00:00Z'), run('stage-build', '2026-01-01T10:05:00Z', { changeSize: { files: 14 }, spend: null })]));
    expect(t.tokens).toBe(1500);
    expect(t.files).toBe(14);
    expect(t.lastAt).toBe(Date.parse('2026-01-01T10:05:00Z'));
  });
  it('reads runs oldest first, whatever the order they come in', () => {
    const late = run('stage-check', '2026-01-01T10:09:00Z', { status: 'running', completedAt: null });
    const t = ticket(item('issue-30', 'running', [late, run('stage-build', '2026-01-01T10:05:00.250Z'), run('plan', '2026-01-01T10:05:00Z')], { standing: { runId: late.id, state: 'running' } }));
    expect(t.runs.map((r) => r.name)).toEqual(['Plan', 'Build', 'Checks']);
    expect(t.column).toBe('check');
    expect(flowStats([t], 0).back).toEqual({});
  });
  it('follows the standing run, even when it is not the last one', () => {
    const standing = run('stage-build', '2026-01-01T10:00:00Z', { status: 'running', completedAt: null });
    const t = ticket(item('issue-31', 'running', [standing, run('stage-check', '2026-01-01T10:05:00Z')], { standing: { runId: standing.id, state: 'running' } }));
    expect(t.column).toBe('build');
  });
  it('puts a ticket that queues for its next stage on that stage, not on the last one it ran', () => {
    const t = ticket(
      item('issue-32', 'queued', [run('stage-build', '2026-01-01T10:00:00Z')], {
        standing: { runId: null, state: 'queued' },
        queued: [{ workflow: `${P}:stage-check`, queuedAt: '2026-01-01T10:10:00Z' }],
      }),
    );
    expect(t.column).toBe('check');
    expect(t.stage?.label).toBe('Checks');
    expect(t.lastAt).toBe(Date.parse('2026-01-01T10:10:00Z'));
  });
  it('keeps every question Archon holds on the ticket, in the order given', () => {
    const t = ticket(item('issue-33', 'waiting', [run('landgate', '2026-01-01T10:00:00Z')]), [held('attention', 'a1'), held('usage_limit', 'n1'), held('attention', 'a2')]);
    expect(t.asks.map((a) => a.ref)).toEqual(['a1', 'n1', 'a2']);
    expect(asksYou(t)).toBe(true);
  });
  it('names the host its links may point to', () => {
    expect(ticket(item('issue-34', 'running', [run('plan', '2026-01-01T10:00:00Z')])).forgeHost).toBe('github.com');
    expect(toTicket({ id: 'cb2', name: 'acme/x', repository_url: null }, item('issue-1', 'running', []), pack, undefined, []).forgeHost).toBeNull();
    const withLogin = { id: 'cb3', name: 'acme/x', repository_url: 'https://x-access-token:secret@git.example:8443/acme/x.git' };
    expect(toTicket(withLogin, item('issue-1', 'running', []), pack, undefined, []).forgeHost).toBe('git.example:8443');
  });
  it('keeps on the flow a ticket whose state this version does not know', () => {
    const t = ticket(item('issue-35', 'brand-new-state' as TicketState, [run('stage-check', '2026-01-01T10:00:00Z')]));
    expect(t.column).toBe('check');
    expect(ticketsOf([t], 'check')).toHaveLength(1);
  });
  it('reads the answers a person gave and skips withdrawn ones and other records', () => {
    const t = ticket(
      item('issue-6', 'running', [run('triage', '2026-01-01T10:00:00Z')], {
        answers: [
          { kind: 'ask', at: '2026-01-01T10:01:00Z', question: 'Build it?', answer: { decision: 'other', text: 'ok' }, chosen: { id: 'other' }, withdrawn: false },
          { kind: 'ask', at: '2026-01-01T10:02:00Z', question: 'Land it?', answer: { decision: 'land', text: '' }, chosen: { id: 'land' }, withdrawn: false },
          { kind: 'ask', at: '2026-01-01T10:03:00Z', question: 'Gone', answer: {}, chosen: {}, withdrawn: true },
          { kind: 'asks_settled', at: '2026-01-01T10:03:00Z' },
          { kind: 'ruling', id: 'r1', text: 'a rule', at: '2026-01-01T10:03:30Z' },
          { kind: 'gate', at: '2026-01-01T10:04:00Z', decision: 'approve', text: 'go' },
          { kind: 'attention', at: '2026-01-01T10:05:00Z', answer: { text: 'try again' } },
          { kind: 'ask', at: '2026-01-01T10:06:00Z', question: 'Which?', answer: { decisions: ['a', 'b'], text: '' }, chosen: null, withdrawn: false },
          null,
        ],
      }),
    );
    expect(t.answers).toEqual([
      { at: '2026-01-01T10:01:00Z', question: 'Build it?', text: 'ok', chose: null },
      { at: '2026-01-01T10:02:00Z', question: 'Land it?', text: null, chose: 'land' },
      { at: '2026-01-01T10:04:00Z', question: '', text: 'go', chose: 'approve' },
      { at: '2026-01-01T10:05:00Z', question: '', text: 'try again', chose: null },
      { at: '2026-01-01T10:06:00Z', question: 'Which?', text: null, chose: 'a, b' },
    ]);
  });
  it('uses the title and link the forge gave, and the raw key for anything that is no issue', () => {
    const t = toTicket(codebase, item('order-abc', 'running', [run('order', '2026-01-01T10:00:00Z')]), pack, { title: 'Sort swatches', url: 'https://github.com/acme/palette/issues/18' }, []);
    expect(t.label).toBe('order-abc');
    expect(t.url).toBe('https://github.com/acme/palette/issues/18');
    expect(t.title).toBe('Sort swatches');
  });
});

describe('mergePacks', () => {
  it('treats the same stage as one, whichever project read the pack', () => {
    const other = readPack(graph);
    const merged = mergePacks([pack, other]);
    const mine = ticket(item('issue-40', 'running', [run('stage-build', '2026-01-01T10:00:00Z')]));
    const shown = merged.stages.get(`${P}:stage-build`) ?? null;
    expect(shown).not.toBe(mine.stage);
    expect(sameStage(shown, mine.stage)).toBe(true);
    expect(sameStage(merged.stages.get(`${P}:plan`) ?? null, mine.stage)).toBe(false);
    expect(sameStage(null, null)).toBe(false);
    expect(merged.backs).toEqual(pack.backs);
  });
});

describe('needsYou', () => {
  it('holds for a failed or stopped ticket on the flow, and for anything Archon holds for a person', () => {
    expect(needsYou(ticket(item('issue-41', 'failed', [run('plan', '2026-01-01T10:00:00Z')])))).toBe(true);
    expect(needsYou(ticket(item('issue-42', 'running', [run('plan', '2026-01-01T10:00:00Z')])))).toBe(false);
    expect(needsYou(ticket(item('issue-43', 'running', [run('plan', '2026-01-01T10:00:00Z')]), [held('usage_limit', 'n1')]))).toBe(true);
  });
  it('holds for a merged ticket that still asks a question', () => {
    const merged = item('issue-44', 'waiting', [run('land', '2026-01-01T10:00:00Z')], { merged: { change: null, at: '2026-01-01T10:01:00Z' } });
    expect(needsYou(ticket(merged, [held('attention', 'a1')]))).toBe(true);
    expect(needsYou(ticket(merged))).toBe(false);
  });
});

describe('ticketsOf', () => {
  it('lists what needs someone first, then the most recently active', () => {
    const running = ticket(item('issue-1', 'running', [run('plan', '2026-01-01T10:00:00Z')]));
    const failed = ticket(item('issue-2', 'failed', [run('plan', '2026-01-01T09:00:00Z')]));
    const queued = ticket(item('issue-3', 'queued', [run('plan', '2026-01-01T11:00:00Z')]));
    const newer = ticket(item('issue-4', 'running', [run('plan', '2026-01-01T12:00:00Z')]));
    expect(ticketsOf([running, failed, queued, newer], 'build').map((t) => t.label)).toEqual(['#2', '#4', '#1', '#3']);
  });
  it('lists a ticket that asks a question before a failed one', () => {
    const failed = ticket(item('issue-2', 'failed', [run('plan', '2026-01-01T12:00:00Z')]));
    const asking = ticket(item('issue-5', 'waiting', [run('plan', '2026-01-01T08:00:00Z')]), [held('attention', 'a1')]);
    expect(ticketsOf([failed, asking], 'build').map((t) => t.label)).toEqual(['#5', '#2']);
  });
  it('orders times by the instant, not by how they are written', () => {
    const a = ticket(item('issue-6', 'running', [run('plan', '2026-01-01T12:00:00.500Z')]));
    const b = ticket(item('issue-7', 'running', [run('plan', '2026-01-01T12:00:00Z')]));
    const c = ticket(item('issue-8', 'running', [run('plan', '2026-01-01T13:30:00+02:00')]));
    expect(ticketsOf([b, c, a], 'build').map((t) => t.label)).toEqual(['#6', '#7', '#8']);
  });
  it('lists merged tickets by merge time, newest first', () => {
    const a = ticket(item('issue-1', 'done', [run('land', '2026-01-01T10:00:00Z')], { merged: { change: null, at: '2026-01-01T10:00:00Z' } }));
    const b = ticket(item('issue-2', 'done', [run('land', '2026-01-01T09:00:00Z')], { merged: { change: null, at: '2026-01-02T10:00:00Z' } }));
    expect(ticketsOf([a, b], 'merged').map((t) => t.label)).toEqual(['#2', '#1']);
  });
});

describe('flowStats', () => {
  const since = Date.parse('2026-01-02T00:00:00Z');
  it('counts moves on to the next card, moves back and merges, since the given time only', () => {
    const t = ticket(
      item(
        'issue-1',
        'done',
        [
          run('order', '2026-01-01T23:00:00Z'),
          run('triage', '2026-01-01T23:10:00Z'),
          run('plan', '2026-01-01T23:50:00Z'),
          run('stage-build', '2026-01-02T01:00:00Z'),
          run('stage-check', '2026-01-02T02:00:00Z'),
          run('stage-build', '2026-01-02T03:00:00Z'),
          run('stage-check', '2026-01-02T04:00:00Z'),
          run('landgate', '2026-01-02T05:00:00Z'),
          run('land', '2026-01-02T05:10:00Z'),
        ],
        { merged: { change: null, at: '2026-01-02T05:11:00Z' } },
      ),
    );
    const fresh = ticket(item('issue-2', 'running', [run('order', '2026-01-02T06:00:00Z')]));
    const stats = flowStats([t, fresh], since);
    expect(stats.moved).toEqual({ build: 0, check: 2, merge: 1, merged: 1 });
    expect(stats.back).toEqual({ [backKey('check', 'build')]: 1 });
  });
  it('counts a move back across more than one card under its own pair', () => {
    const sentBack = ticket(item('issue-4', 'running', [run('landgate', '2026-01-02T01:00:00Z'), run('plan', '2026-01-02T02:00:00Z')]));
    expect(flowStats([sentBack], since).back).toEqual({ [backKey('merge', 'build')]: 1 });
  });
  it('does not count a ticket that skips cards as having passed the ones between', () => {
    const dropped = ticket(item('issue-3', 'done', [run('triage', '2026-01-02T01:00:00Z'), run('close', '2026-01-02T01:05:00Z')]));
    expect(flowStats([dropped], since).moved).toEqual({ build: 0, check: 0, merge: 0, merged: 0 });
  });
});

describe('search, progress and moves', () => {
  const t = toTicket(codebase, item('issue-18', 'waiting', [run('order', '2026-01-01T10:00:00Z'), run('landgate', '2026-01-01T11:00:00Z')]), pack, { title: 'Sort swatches by hue', url: null }, []);
  it('finds a ticket by number, title or project, whatever the case', () => {
    expect(matches(t, '')).toBe(true);
    expect(matches(t, '#18')).toBe(true);
    expect(matches(t, 'SWATCH')).toBe(true);
    expect(matches(t, 'palette')).toBe(true);
    expect(matches(t, 'export')).toBe(false);
  });
  it('says how far a ticket went, off the flow included', () => {
    expect(progress(t)).toBe(3);
    expect(progress(ticket(item('issue-7', 'done', [run('triage', '2026-01-01T10:00:00Z'), run('plan', '2026-01-01T10:05:00Z')])))).toBe(1);
  });
  it('reports a change of card, and nothing for a ticket it sees for the first time', () => {
    const before = new Map([[t.uid, 'check' as const]]);
    expect(movesBetween(before, [t])).toEqual([{ uid: t.uid, label: '#18', from: 'check', to: 'merge' }]);
    expect(movesBetween(new Map(), [t])).toEqual([]);
    expect(movesBetween(new Map([[t.uid, 'merge' as const]]), [t])).toEqual([]);
  });
  it('reports nothing for a ticket that enters or leaves the flow', () => {
    const gone = ticket(item('issue-18', 'done', [run('close', '2026-01-01T10:00:00Z')]));
    expect(movesBetween(new Map([[gone.uid, 'merge' as const]]), [gone])).toEqual([]);
    expect(movesBetween(new Map([[t.uid, null]]), [t])).toEqual([]);
  });
  it('reads an issue number only from an issue key', () => {
    expect(issueNumber('issue-15')).toBe(15);
    expect(issueNumber('issue-15x')).toBeNull();
    expect(issueNumber('issue-007')).toBeNull();
    expect(issueNumber('issue-0')).toBeNull();
    expect(issueNumber('pr-3')).toBeNull();
  });
});

describe('format', () => {
  const now = Date.parse('2026-01-02T12:00:00Z');
  it('says how long ago', () => {
    expect(ago('2026-01-02T11:59:40Z', now)).toBe('just now');
    expect(ago('2026-01-02T11:56:00Z', now)).toBe('4 min ago');
    expect(ago('2026-01-02T09:00:00Z', now)).toBe('3 h ago');
    expect(ago('2025-12-29T12:00:00Z', now)).toBe('4 d ago');
    expect(ago(null, now)).toBe('');
  });
  it('says how long a run took, to now when it has not ended', () => {
    expect(took('2026-01-02T11:57:46Z', '2026-01-02T12:00:00Z', now)).toBe('2m14s');
    expect(took('2026-01-02T11:59:22Z', null, now)).toBe('38s');
    expect(took('2026-01-02T10:55:00Z', null, now)).toBe('1h05m');
  });
  it('rounds token counts', () => {
    expect(tokens(41_300)).toBe('41k tokens');
    expect(tokens(2_843_553)).toBe('2.8M tokens');
    expect(tokens(950)).toBe('950 tokens');
  });
  it('lets only http and https links through', () => {
    expect(safeUrl('https://github.com/acme/palette/pull/1')).toBe('https://github.com/acme/palette/pull/1');
    expect(safeUrl('javascript:alert(1)')).toBeNull();
    expect(safeUrl('data:text/html,x')).toBeNull();
    expect(safeUrl('not a url')).toBeNull();
    expect(safeUrl(null)).toBeNull();
  });
  it('lets a ticket link through only to the host of its project, and never with a login in it', () => {
    expect(safeUrl('https://github.com/acme/palette/pull/1', 'github.com')).toBe('https://github.com/acme/palette/pull/1');
    expect(safeUrl('https://evil.example/acme/palette/pull/1', 'github.com')).toBeNull();
    expect(safeUrl('https://github.com.evil.example/a', 'github.com')).toBeNull();
    expect(safeUrl('https://github.com@evil.example/a/b', 'github.com')).toBeNull();
    expect(safeUrl('https://user:pw@github.com/a/b', 'github.com')).toBeNull();
    expect(safeUrl('https://user@github.com/a/b')).toBeNull();
    expect(safeUrl('https://github.com/a/b', null)).toBeNull();
    expect(safeUrl('https://github.com:8443/a/b', 'github.com')).toBeNull();
    expect(safeUrl('https://git.example:8443/a/b', 'git.example:8443')).toBe('https://git.example:8443/a/b');
  });
  it('reads the project and the wish to open what needs someone from a Slack link', () => {
    expect(landing('/console/p/cb-123/needs-you')).toEqual({ project: 'cb-123', needsYou: true });
    expect(landing('/console/p/cb%20x')).toEqual({ project: 'cb x', needsYou: false });
    expect(landing('/console/p/cb-123/needs-you/')).toEqual({ project: 'cb-123', needsYou: true });
    expect(landing('/console/p/%E0%A4%A/needs-you')).toEqual({ project: 'all', needsYou: false });
    expect(landing('/')).toEqual({ project: 'all', needsYou: false });
    expect(landing('/console/p/')).toEqual({ project: 'all', needsYou: false });
  });
  it('builds the new-issue page for a GitHub repository only, with every field encoded', () => {
    expect(newIssueUrl('https://github.com/acme/palette.git', 'Dark mode & more', 'a=b\n#2', 'factory')).toBe(
      'https://github.com/acme/palette/issues/new?title=Dark+mode+%26+more&body=a%3Db%0A%232&labels=factory',
    );
    expect(newIssueUrl('https://x-access-token:secret@github.com/acme/palette.git', 't', 'b', 'factory')).toBe('https://github.com/acme/palette/issues/new?title=t&body=b&labels=factory');
    expect(newIssueUrl('https://github.com:8443/acme/palette', 't', 'b', 'factory')).toBeNull();
    expect(newIssueUrl('ssh://github.com/acme/palette', 't', 'b', 'factory')).toBeNull();
    expect(newIssueUrl('https://gitlab.com/acme/palette', 't', 'b', 'factory')).toBeNull();
    expect(newIssueUrl('https://github.com/acme/palette/../../evil', 't', 'b', 'factory')).toBeNull();
    expect(newIssueUrl('https://github.com/acme', 't', 'b', 'factory')).toBeNull();
    expect(newIssueUrl(null, 't', 'b', 'factory')).toBeNull();
  });
});
