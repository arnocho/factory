// Keeps the screen in step with Archon: one reading every few seconds while the tab is visible,
// and one right away whenever Archon's attention stream says something changed.
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  issueNumber,
  mergePacks,
  movesBetween,
  projectName,
  readPack,
  ticketUid,
  toTicket,
  type ColumnId,
  type Move,
  type Pack,
  type Subject,
  type Ticket,
} from '../model/flow';
import { api, ApiError, isAbort } from './client';
import type { AttentionItem, Codebase } from './types';

export interface Project {
  id: string;
  /** The repository's short name. */
  name: string;
  repositoryUrl: string | null;
  /** The label that makes the factory pick up an issue of this project, when Archon watches one. */
  label: string | null;
}

export interface Live {
  /** True once a reading went through: before that there is nothing to show. */
  ready: boolean;
  /** Why the last reading failed, or null when it went through. */
  offline: string | null;
  readAt: number | null;
  projects: Project[];
  pack: Pack;
  tickets: Ticket[];
  /** What Archon holds for a person that belongs to no ticket on screen. */
  loose: AttentionItem[];
  /** Why Archon could not use the last answer given to a question, by the question's ref. */
  refusals: Readonly<Record<string, string>>;
  /** Things the last reading could not show in full, in words. */
  notes: string[];
  /** Changes of card seen at the last reading. */
  moves: Move[];
  refresh: () => void;
}

const EVERY_MS = 5000;
const SLOW_EVERY_MS = 60_000;
const TITLE_TRIES = 3;
const EMPTY_PACK: Pack = { stages: new Map(), backs: [] };

interface Slow {
  at: number;
  codebases: Codebase[];
  labels: Map<string, string>;
}

async function readLabels(signal: AbortSignal): Promise<Map<string, string>> {
  const labels = new Map<string, string>();
  try {
    const res = await fetch('/api/observing', { signal, headers: { accept: 'application/json' } });
    if (!res.ok) return labels;
    const data = (await res.json()) as { sources?: { labels?: { label?: unknown; repo?: { path?: unknown } }[] }[] };
    for (const source of data.sources ?? []) {
      for (const l of source.labels ?? []) {
        if (typeof l.label === 'string' && typeof l.repo?.path === 'string') labels.set(l.repo.path.toLowerCase(), l.label);
      }
    }
  } catch (e) {
    if (isAbort(e)) throw e;
  }
  return labels;
}

/** The ticket an attention item is about, when it names one. */
function ticketOf(a: AttentionItem): string | null {
  return a.project?.codebaseId && a.item ? ticketUid(a.project.codebaseId, a.item.key) : null;
}

export function useLive(): Live {
  const [state, setState] = useState<Omit<Live, 'refresh'>>({
    ready: false,
    offline: null,
    readAt: null,
    projects: [],
    pack: EMPTY_PACK,
    tickets: [],
    loose: [],
    refusals: {},
    notes: [],
    moves: [],
  });
  const slow = useRef<Slow | null>(null);
  const packs = useRef(new Map<string, Pack>());
  /** Projects whose pack is due for a fresh read; the one in hand serves until that read goes through. */
  const stale = useRef(new Set<string>());
  const subjects = useRef(new Map<string, Subject>());
  /** Issues whose title needs no more asking, and how many times the others were asked. */
  const settled = useRef(new Set<string>());
  const tries = useRef(new Map<string, number>());
  const kept = useRef(new Map<string, Ticket[]>());
  const before = useRef<Map<string, ColumnId | null> | null>(null);
  const wake = useRef<() => void>(() => {});

  useEffect(() => {
    const abort = new AbortController();
    const { signal } = abort;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let running = false;
    let again = false;

    async function read(): Promise<void> {
      const now = Date.now();
      if (!slow.current || now - slow.current.at > SLOW_EVERY_MS) {
        const [codebases, labels] = await Promise.all([api.codebases(signal), readLabels(signal)]);
        slow.current = { at: now, codebases, labels };
        // Once a minute, packs and unanswered titles are read afresh: a pack can change, a title can arrive late.
        stale.current = new Set(codebases.map((c) => c.id));
        tries.current.clear();
      }
      const codebases = slow.current.codebases.filter((c) => (c.item_packs?.length ?? 0) > 0);

      const attention = await api.attention(signal);
      const asks = new Map<string, AttentionItem[]>();
      const loose: AttentionItem[] = [];
      const refusals = 'answerRefusals' in attention ? attention.answerRefusals : {};
      if ('items' in attention) {
        for (const a of attention.items) {
          const uid = ticketOf(a);
          if (uid) asks.set(uid, [...(asks.get(uid) ?? []), a]);
          else loose.push(a);
        }
      }

      // Each project is read on its own: one that fails keeps its last reading and does not hide the others.
      const notes: string[] = [];
      let unread = 0;
      const perProject = await Promise.all(
        codebases.map(async (c): Promise<Ticket[]> => {
          try {
            let pack = packs.current.get(c.id);
            if (!pack || stale.current.has(c.id)) {
              try {
                const graphs = await Promise.all((c.item_packs ?? []).map((p) => api.graph(p, c.id, signal)));
                pack = mergePacks(graphs.map(readPack));
                packs.current.set(c.id, pack);
                stale.current.delete(c.id);
              } catch (e) {
                // The pack in hand still describes the flow: it serves until a fresh one can be read.
                if (isAbort(e) || !pack) throw e;
              }
            }
            const { items, more } = await api.items(c.id, signal);
            if (more) notes.push(`${projectName(c.name)} has more tickets than Kalvis reads: not all are shown.`);

            // Titles and links come from the forge: asked until the forge has them, a few times at most per minute.
            const wanted = items
              .map((it) => it.item.key)
              .filter((key) => {
                const uid = ticketUid(c.id, key);
                return !settled.current.has(uid) && (tries.current.get(uid) ?? 0) < TITLE_TRIES;
              })
              .map(issueNumber)
              .filter((n): n is number => n !== null)
              .slice(0, 40);
            if (wanted.length > 0) {
              for (const n of wanted) {
                const uid = ticketUid(c.id, `issue-${n}`);
                tries.current.set(uid, (tries.current.get(uid) ?? 0) + 1);
              }
              try {
                const res = await api.subjects(c.id, wanted, signal);
                for (const issue of res.issues) {
                  const uid = ticketUid(c.id, `issue-${issue.number}`);
                  subjects.current.set(uid, { title: issue.title, url: issue.url });
                  if (!issue.pending) settled.current.add(uid);
                }
              } catch (e) {
                if (isAbort(e)) throw e;
                // A ticket without its title still shows, under its number.
              }
            }

            const tickets = items.map((it) => {
              const uid = ticketUid(c.id, it.item.key);
              return toTicket(c, it, pack, subjects.current.get(uid), asks.get(uid) ?? []);
            });
            kept.current.set(c.id, tickets);
            return tickets;
          } catch (e) {
            if (isAbort(e)) throw e;
            unread++;
            const last = kept.current.get(c.id);
            const why = e instanceof ApiError ? e.message : 'its answer could not be read.';
            notes.push(`${projectName(c.name)} could not be read (${why.replace(/\.$/, '')})${last ? ': its last reading is shown.' : '.'}`);
            // The kept tickets still get what Archon holds for a person now: that list was read apart.
            return (last ?? []).map((t) => ({ ...t, asks: asks.get(t.uid) ?? [] }));
          }
        }),
      );
      // When no project at all could be read, nothing on screen is fresh: say so rather than call it live.
      if (codebases.length > 0 && unread === codebases.length) {
        throw new ApiError(0, codebases.length === 1 ? (notes[0] ?? 'Archon does not answer.') : 'No project could be read.');
      }

      const tickets = perProject.flat();
      const shown = new Set(tickets.map((t) => t.uid));
      for (const [uid, items] of asks) if (!shown.has(uid)) loose.push(...items);

      const moves = before.current ? movesBetween(before.current, tickets) : [];
      before.current = new Map(tickets.map((t) => [t.uid, t.column]));

      const labels = slow.current.labels;
      setState({
        ready: true,
        offline: null,
        readAt: Date.now(),
        projects: codebases.map((c) => ({
          id: c.id,
          name: projectName(c.name),
          repositoryUrl: c.repository_url,
          label: labels.get(c.name.toLowerCase()) ?? null,
        })),
        pack: mergePacks(codebases.map((c) => packs.current.get(c.id) ?? EMPTY_PACK)),
        tickets,
        loose,
        refusals,
        notes,
        moves,
      });
    }

    async function tick(): Promise<void> {
      if (running) {
        again = true;
        return;
      }
      running = true;
      clearTimeout(timer);
      try {
        await read();
      } catch (e) {
        if (signal.aborted) return;
        const why = e instanceof ApiError ? e.message : 'Kalvis could not read what Archon answered.';
        // The last good reading stays on screen; `ready` stays as it was, so a first reading that fails shows no ticket at all.
        setState((s) => ({ ...s, offline: why, moves: [] }));
        slow.current = null;
      } finally {
        running = false;
      }
      if (signal.aborted) return;
      if (again) {
        again = false;
        void tick();
      } else if (!document.hidden) {
        timer = setTimeout(() => void tick(), EVERY_MS);
      }
    }

    wake.current = () => void tick();
    const onVisible = () => {
      if (!document.hidden) void tick();
    };
    document.addEventListener('visibilitychange', onVisible);

    // Archon pushes a line each time something starts needing someone, or stops needing them.
    // A stream that Archon closes for good is opened again, a little later each time.
    let soon: ReturnType<typeof setTimeout> | undefined;
    let reopen: ReturnType<typeof setTimeout> | undefined;
    let stream: EventSource | undefined;
    let wait = 2000;
    const open = () => {
      stream = new EventSource('/api/runs/attention/stream');
      stream.onopen = () => {
        wait = 2000;
      };
      stream.onmessage = (e) => {
        // The first line only says the stream is open, and a bookmark only moves the cursor: neither is news.
        if (typeof e.data === 'string' && /"type":"(ready|bookmark)"/.test(e.data)) return;
        clearTimeout(soon);
        soon = setTimeout(() => void tick(), 300);
      };
      stream.onerror = () => {
        if (stream?.readyState !== EventSource.CLOSED) return;
        clearTimeout(reopen);
        reopen = setTimeout(open, wait);
        wait = Math.min(wait * 2, 60_000);
      };
    };
    open();

    void tick();
    return () => {
      abort.abort();
      clearTimeout(timer);
      clearTimeout(soon);
      clearTimeout(reopen);
      stream?.close();
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, []);

  const refresh = useCallback(() => wake.current(), []);
  return { ...state, refresh };
}
