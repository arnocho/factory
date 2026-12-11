# Archon 0.18.0 plus a real Node.js and npm, so the factory's agent runs the same checks as CI
# (lint, typecheck, tests, build) before it opens a pull request. The Archon image only has
# Bun's `node` fallback, at the end of PATH, which /usr/local/bin/node now comes before.
#
# Node comes from the official image, pinned by digest. 26.14.0 is the newest Node 26 the
# official image publishes on 2026-12-09 (nodejs.org released 26.15.0 on 2026-12-07).
FROM node:26.14.0-trixie-slim@sha256:0266f6c9d930c7e62881a56f737231ea23fc02b0e96703da0784a09032f71389 AS node

# Kalvis, the factory's own console (console/): installed from its lockfile with install scripts
# off (console/.npmrc), then type-checked, tested and built. Only the built pages reach the image.
FROM node AS console
WORKDIR /console
COPY console/package.json console/package-lock.json console/.npmrc ./
RUN npm ci --no-audit --no-fund
COPY console/ ./
RUN npm test && npm run build

FROM ghcr.io/coleam00/archon:0.18.0@sha256:98db0acbfe4c8b622dcc855d8ac02ff75c280883e31a7893c39da16183ae71fa
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && node --version && npm --version

# The factory's helpers: the GitHub watcher and the merge sync start next to the server
# (see scripts/factory-entrypoint.sh and scripts/forge-sync.py).
COPY scripts/forge-sync.py /usr/local/bin/factory-forge-sync
COPY scripts/factory-entrypoint.sh /usr/local/bin/factory-entrypoint
COPY scripts/apply-policies.py /usr/local/bin/factory-apply-policies
COPY scripts/live.py /usr/local/bin/factory-live
RUN chmod 0755 /usr/local/bin/factory-forge-sync /usr/local/bin/factory-entrypoint /usr/local/bin/factory-apply-policies \
    /usr/local/bin/factory-live
# The browser the agents drive (`agent-browser`) starts Chromium through this file, which gives
# the page a mouse: without it a page takes headless Chromium for a touch screen, and nothing that
# happens under a pointer can be checked (see scripts/factory-chromium).
COPY scripts/factory-chromium /usr/local/bin/factory-chromium
RUN chmod 0755 /usr/local/bin/factory-chromium
ENV AGENT_BROWSER_EXECUTABLE_PATH=/usr/local/bin/factory-chromium
# The live app (scripts/live.py) runs in a second container made from this image, see
# docker-compose.yml. The project's commands run there as this user, which owns nothing; its
# number is fixed so that a rebuilt image still fits the volume.
RUN useradd --uid 10001 --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin live \
 && install -d -o root -g root -m 0755 /var/lib/factory-live
# The factory's own chat skills (the request interview); the entrypoint installs them into
# Claude's home, which is a volume, at every start.
COPY config/skills /opt/factory/skills
# The factory's rules for every project (the triage bar, the land policy, the rulings);
# scripts/apply-policies.py points each project's stages at them.
COPY config/policy /opt/factory/policy
# The model of each of the factory's roles; the entrypoint installs it into the data volume,
# where the starts read it, at every start.
COPY config/factory-run-config.yaml /opt/factory/factory-run-config.yaml
# The two consoles Archon can serve at port 3000: its own, kept as shipped, and Kalvis. The
# entrypoint copies the one FACTORY_CONSOLE names (docker-compose.yml) to where Archon reads its
# pages, at every start.
RUN install -d /opt/factory/console && cp -a /app/packages/web/dist /opt/factory/console/archon
COPY --from=console /console/dist /opt/factory/console/kalvis
