#!/usr/bin/env python3
"""Keep one project's app running on the laptop, at the commit its default branch is at.

Every minute: ask the repository which commit its default branch is at. When it changed, get that
commit into a new folder, install and build it there, and only once the build passed stop the app
that runs and start the new one. A commit that does not build, or does not start, is refused and
the earlier app runs on (a refused start costs it a short stop: there is one port). An app that
dies is started again.

The app is merged code, so it runs apart from Archon: in a container of its own, which holds no
token and no file of the factory's (see docker-compose.yml). There this program is root only to
run every command of the project (git, npm, the app) as the unprivileged user `live`, each build
with a home of its own, and to stop whatever those commands leave behind. The project's code can
therefore not change this program's records or its next build. It can still use the network.

It reads the repository without credentials, so it follows a public repository only. The project
is a Node app with `build` and `start` scripts, and `start` listens on $PORT.

Settings, from the environment: FACTORY_LIVE_REPO (owner/name; empty turns it off),
FACTORY_LIVE_PORT (3100), FACTORY_LIVE_EVERY (seconds, 60), FACTORY_LIVE_HOME (the volume),
FACTORY_LIVE_USER (live), FACTORY_LIVE_REMOTE (where the repository is read; a test points it at
a local one).
"""
import datetime
import http.client
import json
import os
import pwd
import re
import select
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO = os.environ.get("FACTORY_LIVE_REPO", "").strip()
PORT = os.environ.get("FACTORY_LIVE_PORT", "3100").strip()
EVERY = int(os.environ.get("FACTORY_LIVE_EVERY", "60"))
HOME = os.environ.get("FACTORY_LIVE_HOME", "/var/lib/factory-live")
REMOTE = os.environ.get("FACTORY_LIVE_REMOTE") or f"https://github.com/{REPO}.git"
APP_USER = os.environ.get("FACTORY_LIVE_USER", "live")
BUILDS = os.path.join(HOME, "builds")
STATE = os.path.join(HOME, "state.json")
APP_LOG = os.path.join(HOME, "app.log")
INSTALL = ["npm", "ci", "--no-audit", "--no-fund"]
BUILD = ["npm", "run", "build"]
START = ["npm", "start"]
BUILD_TIMEOUT = 900
START_TIMEOUT = 60
RETRY_AFTER = 600            # a fetch or an install that failed may be the network: try again later
APP_LOG_LIMIT = 5_000_000
COMMIT = re.compile(r"^[0-9a-f]{40}$")
# Root, in the app's own container: the project's commands run as another user. Anything else
# (a test, a developer's shell) runs them as itself and stops only what it started.
ROOT = os.geteuid() == 0
APP_IDS = None
RUNNING = set()              # what we started and have not ended yet


def log(event, **more):
    line = {"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "event": event, "repo": REPO, **{key: value for key, value in more.items() if value is not None}}
    print(json.dumps(line), flush=True)


def env_for(home):
    """What a command of the project sees: no token, its own home, no git settings left by a build."""
    return {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": home,
        "LANG": "C.UTF-8",
        "CI": "1",
        "NEXT_TELEMETRY_DISABLED": "1",
        "npm_config_update_notifier": "false",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
    }


def spawn(args, cwd, env, out):
    """Start a command as the app's user, as its own process group so that all of it can be stopped."""
    who = {"user": APP_IDS[0], "group": APP_IDS[1], "extra_groups": []} if ROOT else {}
    proc = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out,
                            stderr=subprocess.STDOUT, start_new_session=True, **who)
    RUNNING.add(proc)
    return proc


def group_alive(proc):
    proc.poll()
    try:
        os.killpg(proc.pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def end(proc):
    """Stop a command we started and everything in its group, the wrapper's children included."""
    if proc is None:
        return
    for sign, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        if not group_alive(proc):
            break
        try:
            os.killpg(proc.pid, sign)
        except (ProcessLookupError, PermissionError):
            break
        limit = time.monotonic() + wait
        while group_alive(proc) and time.monotonic() < limit:
            time.sleep(0.2)
    RUNNING.discard(proc)


def sweep_processes():
    """As root: kill every process the app's user still runs, whatever group it moved to."""
    if not ROOT:
        return
    for _ in range(25):
        left = []
        for name in os.listdir("/proc"):
            if name.isdigit():
                try:
                    if os.stat(f"/proc/{name}").st_uid == APP_IDS[0]:
                        left.append(int(name))
                except OSError:
                    pass
        if not left:
            return
        for pid in left:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.2)


def run(args, cwd, home, timeout):
    """One command, to its end or to its time limit. Returns (it passed, the end of what it printed)."""
    try:
        proc = spawn(args, cwd, env_for(home), subprocess.PIPE)
    except OSError as error:
        return False, str(error)
    tail, limit, timed_out = b"", time.monotonic() + timeout, False
    os.set_blocking(proc.stdout.fileno(), False)
    while True:
        ready, _, _ = select.select([proc.stdout], [], [], 1)
        if ready:
            chunk = proc.stdout.read(65536)
            if chunk == b"":
                break
            if chunk:
                tail = (tail + chunk)[-600:]
        elif proc.poll() is not None:
            break
        if time.monotonic() > limit:
            timed_out = True
            break
    end(proc)
    proc.stdout.close()
    said = tail.decode("utf-8", "replace")
    if timed_out:
        return False, f"timed out after {timeout} s. {said}"
    return proc.wait() == 0, said


def remote_commit():
    """The commit the default branch is at, or None when the repository cannot be read."""
    passed, out = run(["git", "ls-remote", REMOTE, "HEAD"], HOME, "/nonexistent", 30)
    commit = out.split()[0] if passed and out.split() else ""
    return commit if COMMIT.match(commit) else None


def node_version():
    passed, out = run(["node", "--version"], HOME, "/nonexistent", 30)
    return out.strip() if passed else ""


def folder_of(commit):
    return os.path.join(BUILDS, commit[:12])


def source_of(commit):
    return os.path.join(folder_of(commit), "src")


def home_of(commit):
    return os.path.join(folder_of(commit), "home")


def prepare(commit):
    """That commit, installed and built in its own folder. Returns (it passed, the step, why not)."""
    shutil.rmtree(folder_of(commit), ignore_errors=True)
    for path in (source_of(commit), home_of(commit)):
        os.makedirs(path, exist_ok=True)
        if ROOT:
            os.chown(path, *APP_IDS)
    steps = [
        ("fetch", ["git", "init", "--quiet", "."], 30),
        ("fetch", ["git", "fetch", "--quiet", "--depth", "1", REMOTE, commit], 300),
        ("fetch", ["git", "checkout", "--quiet", "--detach", "FETCH_HEAD"], 60),
        ("install", INSTALL, BUILD_TIMEOUT),
        ("build", BUILD, BUILD_TIMEOUT),
    ]
    for step, args, timeout in steps:
        passed, out = run(args, source_of(commit), home_of(commit), timeout)
        if not passed:
            shutil.rmtree(folder_of(commit), ignore_errors=True)
            return False, step, out.strip()[-300:]
    return True, "", ""


def port_busy():
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", int(PORT))) == 0


def start(commit):
    """Start the app of that commit. None when it cannot start or something else holds the port."""
    sweep_processes()
    if port_busy():
        log("live_port_busy", port=PORT)
        return None
    try:
        if os.path.exists(APP_LOG):
            os.remove(APP_LOG)
        with open(APP_LOG, "ab") as out:      # append mode: the log can be cut while the app writes
            return spawn(START, source_of(commit), {**env_for(home_of(commit)), "PORT": PORT, "NODE_ENV": "production"}, out)
    except OSError as error:
        log("live_error", detail=str(error)[:300])
        return None


def answers(app, timeout=START_TIMEOUT):
    """True once the app answers on its port and still runs; False when it exits or stays silent."""
    if app is None:
        return False
    limit = time.monotonic() + timeout
    while time.monotonic() < limit:
        if app.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=3) as reply:
                good = reply.status < 500
        except urllib.error.HTTPError as error:
            good = error.code < 500
        except (OSError, ValueError, http.client.HTTPException):
            good = False
        if good and app.poll() is None:
            return True
        time.sleep(1)
    return False


def app_said():
    try:
        with open(APP_LOG, "rb") as handle:
            return handle.read()[-300:].decode("utf-8", "replace").strip()
    except OSError:
        return ""


def kept(node):
    """The commit a start before this one served, when its build is still there and still fits."""
    try:
        with open(STATE) as handle:
            state = json.load(handle)
    except (OSError, ValueError):
        return None
    commit = state.get("commit") if state.get("repo") == REPO and state.get("node") == node else None
    return commit if commit and COMMIT.match(commit) and os.path.isdir(source_of(commit)) else None


def keep(commit, node):
    with open(STATE + ".new", "w") as handle:
        json.dump({"repo": REPO, "commit": commit, "port": PORT, "node": node,
                   "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}, handle)
    os.replace(STATE + ".new", STATE)


def sweep_builds(current):
    """Remove every build folder but the one that runs."""
    for name in os.listdir(BUILDS):
        if current is None or name != os.path.basename(folder_of(current)):
            shutil.rmtree(os.path.join(BUILDS, name), ignore_errors=True)


class Live:
    app = None          # the running app's process
    current = None      # the commit it serves
    refused = None      # a commit that does not build or start: not tried again
    later = (None, 0)   # a commit whose fetch or install failed, and when to try it again
    remote_read = True
    node = ""


def tick(live):
    """One round: restart a dead app, then follow the default branch."""
    if live.current and (live.app is None or live.app.poll() is not None):
        end(live.app)
        live.app = start(live.current)
        log("live_restarted" if answers(live.app) else "live_not_answering", commit=live.current[:12], port=PORT)
    wanted = remote_commit()
    if (wanted is not None) != live.remote_read:
        live.remote_read = wanted is not None
        log("live_remote_read_again" if live.remote_read else "live_remote_unreadable")
    if not wanted or wanted in (live.current, live.refused):
        return
    if live.later[0] == wanted and time.monotonic() < live.later[1]:
        return
    still = live.current and live.current[:12]
    passed, step, why = prepare(wanted)
    if not passed:
        if step == "build":
            live.refused = wanted
        else:
            live.later = (wanted, time.monotonic() + RETRY_AFTER)
        log("live_build_failed", commit=wanted[:12], step=step, detail=why, still=still)
        return
    end(live.app)
    live.app = start(wanted)
    if live.app is None:   # the port is held, or nothing can be started: not this commit's doing
        shutil.rmtree(folder_of(wanted), ignore_errors=True)
        live.later = (wanted, time.monotonic() + RETRY_AFTER)
        live.app = start(live.current) if live.current else None
        return
    if answers(live.app):
        live.current, live.refused = wanted, None
        keep(wanted, live.node)
        sweep_builds(wanted)
        log("live_updated", commit=wanted[:12], port=PORT)
        return
    why = app_said()
    end(live.app)
    shutil.rmtree(folder_of(wanted), ignore_errors=True)
    live.refused = wanted
    live.app = start(live.current) if live.current else None
    answers(live.app)
    log("live_start_failed", commit=wanted[:12], detail=why, still=still)


def main():
    global APP_IDS
    if not re.match(r"^[\w.-]+/[\w.-]+$", REPO):
        log("live_off", detail="FACTORY_LIVE_REPO names no repository")
        while True:
            time.sleep(3600)
    if ROOT:
        try:
            user = pwd.getpwnam(APP_USER)
        except KeyError:
            log("live_error", detail=f"no user named {APP_USER}: the app would run as root, so nothing is started")
            sys.exit(1)
        APP_IDS = (user.pw_uid, user.pw_gid)
    try:
        os.nice(10)   # the builds give way to the agents
    except OSError:
        pass
    os.makedirs(BUILDS, exist_ok=True)
    if ROOT:          # the records are ours: the app's user reads them and cannot replace them
        for path in (HOME, BUILDS):
            os.chown(path, 0, 0)
            os.chmod(path, 0o755)
    live = Live()

    def leave(*_):
        for proc in list(RUNNING):
            end(proc)
        sweep_processes()
        sys.exit(0)
    signal.signal(signal.SIGTERM, leave)
    signal.signal(signal.SIGINT, leave)

    live.node = node_version()
    live.current = kept(live.node)
    sweep_builds(live.current)
    if live.current:
        live.app = start(live.current)
        log("live_started" if answers(live.app) else "live_not_answering", commit=live.current[:12], port=PORT)
    while True:
        try:
            tick(live)
            if os.path.exists(APP_LOG) and os.path.getsize(APP_LOG) > APP_LOG_LIMIT:
                os.truncate(APP_LOG, 0)
        except Exception as error:   # one bad round must not end the program: the app would be orphaned
            log("live_error", detail=repr(error)[:300])
        time.sleep(EVERY)


if __name__ == "__main__":
    main()
