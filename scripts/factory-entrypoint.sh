#!/bin/sh
# Start the factory's two helpers next to the Archon server, in the same container, then hand over
# to the image's own entrypoint, which starts the server.
#
# Why one container: Archon follows a run live only when the run's owner process answers on its
# endpoint, a per-user folder under /tmp of the host that runs it. Runs started by a helper in
# another container were "owner not answering" in the console.
#
# - wake: `archon workflow wake --watch`, which reads GitHub every 60 seconds (the factory label,
#   the waits for CI) and starts what follows. The pack calls it the wake timer.
# - forge-sync: keeps Archon, GitHub and Slack in step (merges made on GitHub, answers written
#   on the issue, announcements in Slack; see /usr/local/bin/factory-forge-sync).
#
# Each helper runs as appuser, waits for the server to be healthy, and is restarted if it exits.
set -eu

helper() {
  name=$1
  shift
  (
    until curl -fsS "http://localhost:${PORT:-3000}/api/health" >/dev/null 2>&1; do sleep 2; done
    while true; do
      gosu appuser "$@" || true
      echo "factory: $name exited, restarting in 5 s" >&2
      sleep 5
    done
  ) &
}

# The factory's chat skills (config/skills), refreshed at every start: Claude's home is a volume,
# so the image cannot put them there itself.
mkdir -p /home/appuser/.claude/skills
for skill in /opt/factory/skills/*/; do
  name=$(basename "$skill")
  rm -rf "/home/appuser/.claude/skills/$name"
  cp -R "$skill" "/home/appuser/.claude/skills/$name"
done
chown -R appuser:appuser /home/appuser/.claude/skills

# The factory's writing rule (config/policy/writing.md), as Claude's user-level instructions: every
# agent of every stage and the chat load them, whatever the project.
install -o appuser -g appuser -m 0644 /opt/factory/policy/writing.md /home/appuser/.claude/CLAUDE.md \
  || echo "factory: the writing rule could not be installed" >&2

# The model of each role (config/factory-run-config.yaml), where every start reads it.
install -o appuser -g appuser -m 0644 /opt/factory/factory-run-config.yaml /.archon/factory-run-config.yaml \
  || echo "factory: the model settings could not be installed, the earlier copy stays" >&2

# The factory's rules for every project (config/policy), into each binding that starts a stage
# that reads one (triage, plan, split, build, check, host, the land gate, land, landed), with the
# land gate's switch (FACTORY_LAND_GATE).
gosu appuser python3 /usr/local/bin/factory-apply-policies || true

# The console served at port 3000: Kalvis, the factory's own, or Archon's as shipped
# (FACTORY_CONSOLE in docker-compose.yml). Archon reads its pages from one fixed folder, so the
# chosen console is copied there at every start. Any other name serves Archon's.
case "${FACTORY_CONSOLE:-archon}" in
  kalvis) console=kalvis ;;
  archon) console=archon ;;
  *) echo "factory: no console named '${FACTORY_CONSOLE}', serving Archon's" >&2; console=archon ;;
esac
web=/app/packages/web/dist
rm -rf "$web.new"
if cp -a "/opt/factory/console/$console" "$web.new" && [ -f "$web.new/index.html" ]; then
  rm -rf "$web" && mv "$web.new" "$web"
  chown -R appuser:appuser "$web"
else
  rm -rf "$web.new"
  echo "factory: the $console console could not be installed, the earlier one stays" >&2
fi

cd /app
helper wake bun --cwd /app/packages/cli src/cli.ts workflow wake --watch --json
helper forge-sync python3 /usr/local/bin/factory-forge-sync

exec docker-entrypoint.sh "$@"
