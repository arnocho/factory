import { useEffect, useRef, useState, type RefObject } from 'react';
import type { Project } from '../api/live';
import { useEscape } from '../hooks/useEscape';
import { newIssueUrl } from '../model/format';
import type { Theme } from '../hooks/useTheme';
import { Icon } from './Icon';

interface TopBarProps {
  projects: Project[];
  project: string;
  onProject: (id: string) => void;
  search: string;
  onSearch: (text: string) => void;
  searchRef: RefObject<HTMLInputElement | null>;
  theme: Theme;
  onTheme: () => void;
}

export function TopBar({ projects, project, onProject, search, onSearch, searchRef, theme, onTheme }: TopBarProps) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="mark" aria-hidden="true" />
        Kalvis
      </div>
      {projects.length > 1 && (
        <div className="seg" role="group" aria-label="Project">
          <button type="button" aria-pressed={project === 'all'} onClick={() => onProject('all')}>
            All projects
          </button>
          {projects.map((p) => (
            <button key={p.id} type="button" aria-pressed={project === p.id} onClick={() => onProject(p.id)}>
              {p.name}
            </button>
          ))}
        </div>
      )}
      <span className="grow" />
      <label className="field">
        <Icon name="search" />
        <span className="sr">Search a ticket</span>
        <input
          ref={searchRef}
          type="search"
          placeholder="Search a ticket"
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          onKeyDown={(e) => {
            if (e.key !== 'Escape') return;
            e.stopPropagation();
            onSearch('');
            e.currentTarget.blur();
          }}
        />
        <kbd>⌘K</kbd>
      </label>
      <NewTicket projects={projects} project={project} />
      <button
        type="button"
        className="btn ghost icon"
        onClick={onTheme}
        title={theme === 'dark' ? 'Switch to the light theme' : 'Switch to the dark theme'}
        aria-label={theme === 'dark' ? 'Switch to the light theme' : 'Switch to the dark theme'}
      >
        <Icon name={theme === 'dark' ? 'sun' : 'moon'} />
      </button>
    </header>
  );
}

/**
 * A new ticket is an issue on the project's repository, with the label the factory watches.
 * Kalvis fills the issue page in and opens it: the issue exists only once it is submitted there.
 */
function NewTicket({ projects, project }: { projects: Project[]; project: string }) {
  const [open, setOpen] = useState(false);
  const [target, setTarget] = useState('');
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const wrap = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => {
      if (wrap.current && e.target instanceof Node && !wrap.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('pointerdown', away);
    return () => document.removeEventListener('pointerdown', away);
  }, [open]);
  // Escape closes this box and nothing behind it, and hands the focus back to the button that opened it.
  useEscape(open, () => {
    setOpen(false);
    opener.current?.focus();
  });

  const chosen = projects.find((p) => p.id === target) ?? projects.find((p) => p.id === project) ?? projects[0];
  const url = chosen && title.trim() ? newIssueUrl(chosen.repositoryUrl, title.trim(), body, chosen.label ?? '') : null;
  const noAddress = chosen !== undefined && newIssueUrl(chosen.repositoryUrl, 'x', '', '') === null;

  return (
    <div className="pop-wrap" ref={wrap}>
      <button ref={opener} type="button" className="btn" aria-expanded={open} aria-haspopup="dialog" onClick={() => setOpen((o) => !o)} disabled={projects.length === 0}>
        <Icon name="plus" />
        New ticket
      </button>
      {open && chosen && (
        <div className="pop" role="dialog" aria-label="New ticket">
          {projects.length > 1 && (
            <label>
              Project
              <select value={chosen.id} onChange={(e) => setTarget(e.target.value)}>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            Title
            <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="What should change" autoFocus />
          </label>
          <label>
            Details
            <textarea value={body} onChange={(e) => setBody(e.target.value)} placeholder="What you expect, and how to tell it is done" />
          </label>
          <p className="note">
            {noAddress
              ? 'This project has no GitHub address Kalvis can open.'
              : chosen.label
                ? `Opens GitHub with the issue filled in and the "${chosen.label}" label set. The ticket exists once you submit it there.`
                : 'Opens GitHub with the issue filled in. Archon watches no label on this project: add the right one there before you submit.'}
          </p>
          <div className="row">
            <a
              className="btn small"
              href={url ?? undefined}
              aria-disabled={url === null}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => {
                if (!url) return;
                setOpen(false);
                opener.current?.focus();
              }}
            >
              Open on GitHub
              <Icon name="out" />
            </a>
          </div>
        </div>
      )}
    </div>
  );
}
