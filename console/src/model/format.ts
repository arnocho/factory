/** `4 min ago`, `3 h ago`, `2 d ago`: how long since an ISO time. */
export function ago(iso: string | null | undefined, now: number): string {
  if (!iso) return '';
  const ms = now - Date.parse(iso);
  if (!Number.isFinite(ms)) return '';
  const s = Math.max(0, Math.round(ms / 1000));
  if (s < 60) return 'just now';
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 48) return `${h} h ago`;
  return `${Math.round(h / 24)} d ago`;
}

/** `2m14s`, `1h05m`, `38s`: how long between two ISO times. */
export function took(from: string, to: string | null, now: number): string {
  const ms = (to ? Date.parse(to) : now) - Date.parse(from);
  if (!Number.isFinite(ms) || ms < 0) return '';
  const s = Math.round(ms / 1000);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m${String(s % 60).padStart(2, '0')}s`;
  return `${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}m`;
}

/** `41k tokens`, `2.8M tokens`. */
export function tokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M tokens`;
  if (n >= 1000) return `${Math.round(n / 1000)}k tokens`;
  return `${n} tokens`;
}

/**
 * A link is shown only when it is plain http or https and carries no login.
 * With a host, it must also point to that very host: a ticket's links go to its project's forge and nowhere else.
 */
export function safeUrl(url: string | null | undefined, host?: string | null): string | null {
  if (!url) return null;
  try {
    const u = new URL(url);
    if (u.protocol !== 'https:' && u.protocol !== 'http:') return null;
    if (u.username || u.password) return null;
    // `host` carries the port when there is one: another port is another server.
    if (host !== undefined && u.host !== host) return null;
    return u.toString();
  } catch {
    return null;
  }
}

/** The page on GitHub that opens a new issue, already filled in. Nothing is created until it is submitted there. */
export function newIssueUrl(repositoryUrl: string | null | undefined, title: string, body: string, label: string): string | null {
  if (!repositoryUrl) return null;
  let u: URL;
  try {
    u = new URL(repositoryUrl);
  } catch {
    return null;
  }
  // Only the host and the path are used, so a login written in the address never reaches the link.
  if ((u.protocol !== 'https:' && u.protocol !== 'http:') || u.host !== 'github.com') return null;
  const path = u.pathname.replace(/\.git$/, '').replace(/\/+$/, '');
  if (!/^\/[\w.-]+\/[\w.-]+$/.test(path)) return null;
  const q = new URLSearchParams({ title, body, labels: label });
  return `https://github.com${path}/issues/new?${q.toString()}`;
}

/**
 * The address the factory's Slack messages point to, `/console/p/<project id>/needs-you`:
 * which project to show, and whether to open the first ticket that needs someone.
 */
export function landing(pathname: string): { project: string; needsYou: boolean } {
  const m = /^\/console\/p\/([^/]+)(\/needs-you)?(?:\/|$)/.exec(pathname);
  if (!m?.[1]) return { project: 'all', needsYou: false };
  try {
    return { project: decodeURIComponent(m[1]), needsYou: m[2] !== undefined };
  } catch {
    return { project: 'all', needsYou: false };
  }
}
