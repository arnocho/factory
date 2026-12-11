import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import {
  asksYou,
  backKey,
  sameStage,
  COLUMN_LABEL,
  COLUMNS,
  flowStats,
  KINDS,
  MOVED_WORD,
  ticketsOf,
  type ColumnId,
  type Kind,
  type Move,
  type Pack,
  type Stage,
  type Ticket,
} from '../model/flow';
import { ago } from '../model/format';
import { StateChip } from './Chip';

const WEEK_MS = 7 * 24 * 3600 * 1000;
const SHOWN = 4;
const TOKEN_MS = 5200;

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface Token {
  id: number;
  label: string;
  from: ColumnId;
  to: ColumnId;
}

interface FlowProps {
  ready: boolean;
  offline: string | null;
  /** Things the last reading could not show in full. */
  notes: string[];
  readAt: number | null;
  now: number;
  /** Tickets of the chosen project: what the heading and the counters speak of. */
  scope: Ticket[];
  /** The same after the search: what the cards list. */
  tickets: Ticket[];
  /** How many tickets hold a question for a person, and how many others need a look. */
  waiting: number;
  look: number;
  pack: Pack;
  moves: Move[];
  selected: string | null;
  onSelect: (uid: string) => void;
  showProject: boolean;
  searching: boolean;
}

export function Flow(props: FlowProps) {
  const { scope, tickets, pack, moves, selected, onSelect, now } = props;
  const [open, setOpen] = useState<ColumnId | null>(null);
  const sheet = useRef<HTMLDivElement>(null);
  const nodes = useRef<(HTMLElement | null)[]>([]);
  const [boxes, setBoxes] = useState<Box[]>([]);
  const [tokens, setTokens] = useState<Token[]>([]);
  const nextToken = useRef(1);
  const timers = useRef(new Set<ReturnType<typeof setTimeout>>());

  // Where the five cards sit, so the arrows can be drawn between them.
  useLayoutEffect(() => {
    const el = sheet.current;
    if (!el) return;
    const measure = () => {
      const origin = el.getBoundingClientRect();
      const next = nodes.current.slice(0, COLUMNS.length).map((n) => {
        const r = n?.getBoundingClientRect();
        return r
          ? { x: Math.round(r.left - origin.left), y: Math.round(r.top - origin.top), w: Math.round(r.width), h: Math.round(r.height) }
          : { x: 0, y: 0, w: 0, h: 0 };
      });
      setBoxes((prev) => (JSON.stringify(prev) === JSON.stringify(next) ? prev : next));
    };
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    for (const n of nodes.current) if (n) observer.observe(n);
    measure();
    return () => observer.disconnect();
  }, []);

  // A ticket on screen that changed card since the last reading travels along the flow, then leaves.
  // Each batch has its own timer: the next reading must not cancel the departure of this one's tokens.
  const visible = useRef(new Set<string>());
  visible.current = new Set(tickets.map((t) => t.uid));
  useEffect(() => {
    const fresh = moves
      .filter((m) => visible.current.has(m.uid))
      .slice(0, 6)
      .map((m) => ({ id: nextToken.current++, label: m.label, from: m.from, to: m.to }));
    if (fresh.length === 0) return;
    setTokens((t) => [...t, ...fresh]);
    const ids = new Set(fresh.map((t) => t.id));
    const timer = setTimeout(() => {
      timers.current.delete(timer);
      setTokens((t) => t.filter((x) => !ids.has(x.id)));
    }, TOKEN_MS);
    timers.current.add(timer);
  }, [moves]);
  useEffect(() => {
    const all = timers.current;
    return () => {
      for (const timer of all) clearTimeout(timer);
    };
  }, []);

  const stats = useMemo(() => flowStats(scope, now - WEEK_MS), [scope, now]);
  const byColumn = useMemo(() => COLUMNS.map((c) => ticketsOf(tickets, c)), [tickets]);
  const inFlow = scope.filter((t) => t.column && t.column !== 'merged');
  const count = (state: Ticket['state']) => inFlow.filter((t) => t.state === state && !asksYou(t)).length;
  const matching = tickets.filter((t) => t.column !== null).length;

  const measured = boxes.length === COLUMNS.length && boxes.every((b) => b.w > 0);
  const backs = pack.backs.filter((e) => (stats.back[backKey(e.from, e.to)] ?? 0) > 0);
  // Each loop dips just under the cards it passes, and under the loop drawn before it.
  const depths: number[] = [];
  if (measured) {
    for (const e of backs) {
      const under = Math.max(...boxes.slice(KINDS.indexOf(e.to), KINDS.indexOf(e.from) + 1).map((b) => b.y + b.h));
      depths.push(Math.max(under + 40, (depths.at(-1) ?? 0) + 40));
    }
  }
  const depth = (k: number): number => depths[k] ?? 0;
  const liveEdges = new Set(tokens.map((t) => `${t.from}>${t.to}`));

  const { waiting, look } = props;
  let title = 'Nothing waits on you';
  if (!props.ready) title = props.offline ? 'Archon does not answer' : 'Reading the factory';
  else if (waiting > 0) title = `${waiting} ${waiting === 1 ? 'question is' : 'questions are'} waiting on you`;
  else if (look > 0) title = `${look} ${look === 1 ? 'ticket needs' : 'tickets need'} a look`;
  const lastReading = props.readAt ? ago(new Date(props.readAt).toISOString(), now) : null;
  let label = 'Factory · live';
  if (props.offline) label = lastReading ? `Factory · last reading ${lastReading}` : 'Factory · no answer';

  return (
    <div className="canvas">
      {(props.offline || props.notes.length > 0) && (
        <div className="banner" role="status">
          {props.offline && <span>{props.offline}{lastReading ? ` What is on screen is the reading of ${lastReading}.` : ''}</span>}
          {props.notes.map((n) => (
            <span key={n}>{n}</span>
          ))}
        </div>
      )}
      <div className="sheet" ref={sheet} style={depths.length > 0 ? ({ '--need': `${Math.max(...depths) + 96}px` } as React.CSSProperties) : undefined}>
        <div className="head">
          <p className={props.offline ? 'label off' : 'label'}>{label}</p>
          <h1>{title}</h1>
          <div className="line">
            <span>
              <i className="dot" style={{ background: 'var(--running-solid)' }} />
              Running <b>{count('running')}</b>
            </span>
            <span>
              <i className="dot" style={{ background: 'var(--mauve-9)' }} />
              Queued <b>{count('queued')}</b>
            </span>
            <span>
              <i className="dot" style={{ background: 'var(--warn-solid)' }} />
              Waiting <b>{count('waiting')}</b>
            </span>
            <span>
              <i className="dot" style={{ background: 'var(--success-solid)' }} />
              Merged, 7 days <b>{stats.moved.merged}</b>
            </span>
            {props.searching && <span>{matching === 1 ? '1 ticket matches' : `${matching} tickets match`}</span>}
          </div>
        </div>

        <div className="nodes">
          {COLUMNS.map((column, i) => (
            <StageCard
              key={column}
              index={i}
              column={column}
              tickets={byColumn[i] ?? []}
              stages={column === 'merged' ? [] : stagesOf(pack, column)}
              ready={props.ready}
              open={open === column}
              onToggle={() => setOpen((o) => (o === column ? null : column))}
              selected={selected}
              onSelect={onSelect}
              showProject={props.showProject}
              setRef={(el) => {
                nodes.current[i] = el;
              }}
            />
          ))}
        </div>

        {measured && (
          <>
            <svg className="edges" aria-hidden="true">
              <defs>
                {(['', 'live', 'back'] as const).map((kind) => (
                  <marker key={kind} id={`kv-arrow${kind && `-${kind}`}`} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
                    <path d="M0.5,0.8 L7.2,4 L0.5,7.2 z" className={`mk ${kind}`} />
                  </marker>
                ))}
              </defs>
              {boxes.slice(0, -1).map((b, i) => {
                const next = boxes[i + 1] as Box;
                const live = liveEdges.has(`${COLUMNS[i]}>${COLUMNS[i + 1]}`);
                const y = b.y + 20;
                return (
                  <path
                    key={i}
                    className={live ? 'edge live' : 'edge'}
                    d={`M${b.x + b.w + 2},${y} L${next.x - 3},${y}`}
                    markerEnd={`url(#kv-arrow${live ? '-live' : ''})`}
                  />
                );
              })}
              {backs.map((e, k) => {
                const from = boxes[KINDS.indexOf(e.from)] as Box;
                const to = boxes[KINDS.indexOf(e.to)] as Box;
                const x1 = from.x + from.w / 2 - 16;
                const x2 = to.x + to.w / 2 + 16;
                const y1 = from.y + from.h + 2;
                const y2 = to.y + to.h + 5;
                const dep = bend(y1, y2, depth(k));
                return <path key={backKey(e.from, e.to)} className="edge back" d={`M${x1},${y1} C${x1},${dep} ${x2},${dep} ${x2},${y2}`} markerEnd="url(#kv-arrow-back)" />;
              })}
            </svg>
            {boxes.slice(0, -1).map((b, i) => {
              const next = boxes[i + 1] as Box;
              const to = COLUMNS[i + 1] as Exclude<ColumnId, 'intake'>;
              const n = stats.moved[to];
              return (
                <span key={to} className={n === 0 ? 'elabel zero' : 'elabel'} style={{ left: (b.x + b.w + next.x) / 2, top: b.y - 20 }}>
                  {n} {MOVED_WORD[to]}
                </span>
              );
            })}
            {backs.map((e, k) => {
              const from = boxes[KINDS.indexOf(e.from)] as Box;
              const to = boxes[KINDS.indexOf(e.to)] as Box;
              const x1 = from.x + from.w / 2 - 16;
              const x2 = to.x + to.w / 2 + 16;
              return (
                <span key={backKey(e.from, e.to)} className="elabel" style={{ left: (x1 + x2) / 2, top: depth(k) }}>
                  sent back · {stats.back[backKey(e.from, e.to)]}
                </span>
              );
            })}
            {tokens.map((t) => {
              const path = travel(boxes, t.from, t.to);
              if (!path) return null;
              const style = { '--x0': `${path.x0}px`, '--y0': `${path.y}px`, '--x1': `${path.x1}px`, '--y1': `${path.y}px` } as React.CSSProperties;
              return (
                <span key={t.id} className="token moving" style={style}>
                  {t.label}
                </span>
              );
            })}
          </>
        )}
      </div>
      <div className="legend">
        <span>
          <i className="l" />
          moves on
        </span>
        <span>
          <i className="l b" />
          goes back
        </span>
        <span>
          <span className="token">#1</span>
          moving right now
        </span>
        <span>
          <i className="oc" />
          open stage
        </span>
        <span>counts over the last 7 days</span>
      </div>
    </div>
  );
}

/** The control depth that makes a loop's lowest point sit at `lowest`, whatever the two ends. */
function bend(y1: number, y2: number, lowest: number): number {
  return (lowest - 0.125 * y1 - 0.125 * y2) / 0.75;
}

/** A token leaves the edge of its card and stops in the gap just before the card it goes to. */
function travel(boxes: Box[], from: ColumnId, to: ColumnId): { x0: number; x1: number; y: number } | null {
  const a = boxes[COLUMNS.indexOf(from)];
  const b = boxes[COLUMNS.indexOf(to)];
  if (!a || !b) return null;
  const forward = COLUMNS.indexOf(to) > COLUMNS.indexOf(from);
  const before = boxes[COLUMNS.indexOf(to) + (forward ? -1 : 1)] ?? a;
  const x0 = forward ? a.x + a.w + 16 : a.x - 16;
  const x1 = forward ? (before.x + before.w + b.x) / 2 : (b.x + b.w + before.x) / 2;
  return { x0, x1, y: a.y + 20 };
}

function stagesOf(pack: Pack, column: Kind): Stage[] {
  return [...pack.stages.values()].filter((s) => s.column === column).sort((a, b) => a.order - b.order);
}

interface StageCardProps {
  index: number;
  column: ColumnId;
  tickets: Ticket[];
  stages: Stage[];
  ready: boolean;
  open: boolean;
  onToggle: () => void;
  selected: string | null;
  onSelect: (uid: string) => void;
  showProject: boolean;
  setRef: (el: HTMLElement | null) => void;
}

function StageCard({ index, column, tickets, stages, ready, open, onToggle, selected, onSelect, showProject, setRef }: StageCardProps) {
  const row = (t: Ticket) => <TicketRow key={t.uid} ticket={t} selected={t.uid === selected} onSelect={onSelect} showProject={showProject} />;
  // The selected ticket stays in sight even when the card shows its first few only.
  const first = tickets.slice(0, SHOWN);
  const picked = tickets.find((t) => t.uid === selected);
  const shown = picked && !first.includes(picked) ? [...first.slice(0, SHOWN - 1), picked] : first;
  const hidden = tickets.length - shown.length;
  const unplaced = tickets.filter((t) => !stages.some((s) => sameStage(s, t.stage)));

  return (
    <section className={open ? 'node open' : 'node'} ref={setRef} aria-label={`${COLUMN_LABEL[column]}, ${tickets.length === 1 ? '1 ticket' : `${tickets.length} tickets`}`}>
      <button type="button" className="node-head" aria-expanded={open} onClick={onToggle}>
        <span className="n">{String(index + 1).padStart(2, '0')}</span>
        <span className="t">{COLUMN_LABEL[column]}</span>
        <span className="count">{tickets.length}</span>
      </button>
      <div className="node-body">
        {open && stages.length > 0 ? (
          <>
            {unplaced.map(row)}
            {stages.map((s) => {
              const here = tickets.filter((t) => sameStage(s, t.stage));
              return (
                <div key={s.name}>
                  <div className={here.length > 0 ? 'b-step on' : 'b-step'} title={s.hint ?? undefined}>
                    <i />
                    <span>{s.label}</span>
                  </div>
                  {here.map(row)}
                </div>
              );
            })}
          </>
        ) : (
          <>
            {(open ? tickets : shown).map(row)}
            {tickets.length === 0 && ready && <div className="more">No ticket</div>}
            {!open && hidden > 0 && (
              <button type="button" className="more" onClick={onToggle}>
                +{hidden} more
              </button>
            )}
          </>
        )}
      </div>
    </section>
  );
}

function TicketRow({ ticket, selected, onSelect, showProject }: { ticket: Ticket; selected: boolean; onSelect: (uid: string) => void; showProject: boolean }) {
  return (
    <button type="button" className={selected ? 't-row sel' : 't-row'} aria-current={selected ? 'true' : undefined} onClick={() => onSelect(ticket.uid)}>
      <span className="id">{ticket.label}</span>
      <StateChip ticket={ticket} />
      <span className={ticket.title ? 'ti' : 'ti none'}>{ticket.title ?? 'No title yet'}</span>
      {showProject && <span className="pj">{ticket.project}</span>}
    </button>
  );
}
