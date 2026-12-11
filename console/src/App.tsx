import { Component, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { useLive } from './api/live';
import { Flow } from './components/Flow';
import { Icon } from './components/Icon';
import { TicketPanel } from './components/TicketPanel';
import { TopBar } from './components/TopBar';
import { PANEL_MAX, PANEL_MIN, usePanel } from './hooks/usePanel';
import { useTheme } from './hooks/useTheme';
import { asksYou, matches, needsYou } from './model/flow';
import { landing } from './model/format';

export function App() {
  return (
    <Tripped>
      <Console />
    </Tripped>
  );
}

function Console() {
  const live = useLive();
  const [theme, toggleTheme] = useTheme();
  const panel = usePanel();
  const [arrival] = useState(() => landing(window.location.pathname));
  const [project, setProject] = useState(arrival.project);
  const [search, setSearch] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const searchRef = useRef<HTMLInputElement>(null);
  const openFirst = useRef(arrival.needsYou);

  // Times on screen ("4 min ago") follow each reading, each reading that failed, and the clock in between.
  useEffect(() => setNow(Date.now()), [live.readAt, live.failedAt]);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);

  // Escape closes the open ticket. A box that is open above it (new ticket, a confirmation) takes the key first.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        searchRef.current?.focus();
        searchRef.current?.select();
      } else if (e.key === 'Escape') {
        const el = document.activeElement;
        if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement || el instanceof HTMLSelectElement) return;
        setSelected(null);
      }
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  const scope = live.projects.some((p) => p.id === project) ? project : 'all';
  const inScope = useMemo(() => live.tickets.filter((t) => scope === 'all' || t.codebaseId === scope), [live.tickets, scope]);
  const visible = useMemo(() => inScope.filter((t) => matches(t, search)), [inScope, search]);
  const needs = useMemo(() => inScope.filter(needsYou), [inScope]);
  const loose = useMemo(() => live.loose.filter((a) => scope === 'all' || a.project?.codebaseId === scope), [live.loose, scope]);
  const ticket = live.tickets.find((t) => t.uid === selected) ?? null;

  // What the heading counts: questions for a person first, then everything else that needs a look.
  const waiting = needs.reduce((n, t) => n + t.asks.filter((a) => a.kind === 'attention').length, 0) + loose.filter((a) => a.kind === 'attention').length;
  const look = needs.filter((t) => !asksYou(t)).length + loose.filter((a) => a.kind !== 'attention').length;
  const calls = needs.length + loose.length;

  useEffect(() => {
    document.title = calls > 0 ? `(${calls}) Kalvis` : 'Kalvis';
  }, [calls]);

  const select = (uid: string | null) => {
    setSelected(uid);
    if (uid) panel.setFolded(false);
  };

  // Arriving from a "needs you" link: open the first ticket that needs someone, once.
  const first = needs[0]?.uid;
  const { setFolded } = panel;
  useEffect(() => {
    if (!openFirst.current || !live.ready) return;
    openFirst.current = false;
    if (first) {
      setSelected(first);
      setFolded(false);
    }
  }, [live.ready, first, setFolded]);

  return (
    <div className="app">
      <TopBar
        projects={live.projects}
        project={scope}
        onProject={setProject}
        search={search}
        onSearch={setSearch}
        searchRef={searchRef}
        theme={theme}
        onTheme={toggleTheme}
      />
      <main className={panel.folded ? 'work folded' : 'work'} style={{ '--side-w': `${panel.width}px` } as React.CSSProperties}>
        <Flow
          ready={live.ready}
          offline={live.offline}
          notes={live.notes}
          readAt={live.readAt}
          now={now}
          scope={inScope}
          tickets={visible}
          waiting={waiting}
          look={look}
          pack={live.pack}
          moves={live.moves}
          arrivals={live.arrivals}
          selected={selected}
          onSelect={select}
          showProject={scope === 'all' && live.projects.length > 1}
          searching={search.trim().length > 0}
        />
        {panel.folded ? (
          <aside className="rail" aria-label="Ticket panel, folded">
            <button type="button" className="btn ghost icon" onClick={() => panel.setFolded(false)} title="Open the panel" aria-label="Open the panel">
              <Icon name="foldLeft" />
            </button>
            {calls > 0 && (
              <span className="count" title={calls === 1 ? '1 ticket needs you' : `${calls} tickets need you`}>
                {calls}
              </span>
            )}
          </aside>
        ) : (
          <aside className="side" aria-label="Ticket">
            <div
              className={panel.dragging ? 'grip drag' : 'grip'}
              role="separator"
              aria-orientation="vertical"
              aria-label="Resize the panel"
              aria-valuenow={panel.width}
              aria-valuemin={PANEL_MIN}
              aria-valuemax={PANEL_MAX}
              tabIndex={0}
              {...panel.grip}
            />
            <TicketPanel
              ticket={ticket}
              needs={needs}
              loose={loose}
              refusals={live.refusals}
              ready={live.ready}
              offline={live.offline}
              readAt={live.readAt}
              now={now}
              onSelect={select}
              onFold={() => panel.setFolded(true)}
              refresh={live.refresh}
            />
          </aside>
        )}
      </main>
    </div>
  );
}

/** If something Archon sent breaks the screen, say so instead of leaving a blank page. */
class Tripped extends Component<{ children: ReactNode }, { broken: boolean }> {
  override state = { broken: false };
  static getDerivedStateFromError(): { broken: boolean } {
    return { broken: true };
  }
  override render(): ReactNode {
    if (!this.state.broken) return this.props.children;
    return (
      <div className="tripped" role="alert">
        <h1>Kalvis tripped on something Archon sent</h1>
        <p>Nothing was changed in the factory. Reloading the page reads it again.</p>
        <button type="button" className="btn" onClick={() => window.location.reload()}>
          Reload
        </button>
      </div>
    );
  }
}
