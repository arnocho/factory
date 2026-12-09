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
# - forge-sync: answers the merge question when a pull request was merged or closed on GitHub
#   (see /usr/local/bin/factory-forge-sync).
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

cd /app
helper wake bun --cwd /app/packages/cli src/cli.ts workflow wake --watch --json
helper forge-sync python3 /usr/local/bin/factory-forge-sync

exec docker-entrypoint.sh "$@"
