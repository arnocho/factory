import { createHash } from 'node:crypto';
import type { IncomingMessage, ServerResponse } from 'node:http';
import react from '@vitejs/plugin-react';
import { loadEnv, type Plugin } from 'vite';
import { defineConfig } from 'vitest/config';
import { mockApi } from './mock/server.ts';

type Middlewares = { use: (fn: (req: IncomingMessage, res: ServerResponse, next: () => void) => void) => void };

/**
 * Refuses the /api calls a browser marks as sent by another website.
 * The dev server forwards /api to Archon, whose API asks for no login, so this door must open for Kalvis's own page only.
 * A program that is no browser sends no such mark and passes: it could call Archon directly anyway.
 */
function ownPageOnly(): Plugin {
  const guard = (middlewares: Middlewares): void => {
    middlewares.use((req, res, next) => {
      // The same prefix the proxy forwards, so nothing it forwards escapes the check.
      if (!req.url?.startsWith('/api')) return next();
      const site: unknown = req.headers['sec-fetch-site'];
      const origin: unknown = req.headers.origin;
      const fromElsewhere =
        (typeof site === 'string' && site !== 'same-origin' && site !== 'none') ||
        (typeof origin === 'string' && origin !== `http://${String(req.headers.host)}`);
      if (!fromElsewhere) return next();
      res.statusCode = 403;
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ error: 'Kalvis answers its own page only.' }));
    });
  };
  return {
    name: 'kalvis-own-page-only',
    configureServer: (server) => guard(server.middlewares),
    configurePreviewServer: (server) => guard(server.middlewares),
  };
}

/**
 * The built page says what it may load: its own files and nothing else, no outside address, no inline code but the theme line.
 * Only the build gets it: the dev server adds inline code of its own.
 */
function closedPage(): Plugin {
  return {
    name: 'kalvis-closed-page',
    apply: 'build',
    transformIndexHtml: {
      order: 'post',
      handler(html) {
        const inline = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)].map((m) => `'sha256-${createHash('sha256').update(m[1] ?? '').digest('base64')}'`);
        const policy = [
          "default-src 'none'",
          `script-src 'self' ${inline.join(' ')}`.trim(),
          "style-src 'self'",
          "font-src 'self'",
          "img-src 'self' data:",
          "connect-src 'self'",
          "base-uri 'none'",
          "form-action 'none'",
        ].join('; ');
        const out = html.replace(/<head>/i, `<head>\n    <meta http-equiv="Content-Security-Policy" content="${policy}" />`);
        if (out === html) throw new Error('index.html has no <head> to carry the page policy');
        return out;
      },
    },
  };
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', 'KALVIS_');
  // `npm run dev:mock` serves made-up tickets from this machine and never calls Archon or GitHub.
  const mock = mode === 'mock';
  return {
    plugins: [react(), ownPageOnly(), closedPage(), ...(mock ? [mockApi()] : [])],
    server: {
      host: '127.0.0.1',
      port: mock ? 5181 : 5180,
      strictPort: true,
      proxy: mock ? undefined : { '/api': { target: env.KALVIS_ARCHON_URL ?? 'http://127.0.0.1:3000' } },
    },
    // The preview of a build forwards nothing: the built page is meant to be served by Archon itself.
    preview: { host: '127.0.0.1', port: 5182, strictPort: true, proxy: {} },
    // No file is ever folded into the page as a data: address, which the page policy would refuse for fonts.
    build: { target: 'es2022', assetsInlineLimit: 0 },
    test: { environment: 'node', include: ['src/**/*.test.ts'] },
  };
});
