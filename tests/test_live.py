"""Cases for scripts/live.py, run for real against a local repository that stands for GitHub and a
tiny Node app without dependencies. Needs git, node and npm. Run: python3 -I tests/test_live.py scripts/live.py
Run as root in a container made from the image, it also covers what only root does there: the project's
commands run as the user `live`."""
import json, os, signal, socket, subprocess, sys, tempfile, time, urllib.request

SCRIPT = os.path.abspath(sys.argv[1])
TMP = tempfile.mkdtemp(prefix="factory-live-test-")
REPO, HOME = os.path.join(TMP, "repo"), os.path.join(TMP, "home")
ROOT = os.geteuid() == 0
if ROOT: os.chmod(TMP, 0o755)   # the user the app runs as must reach the repository
with socket.socket() as probe:
    probe.bind(("127.0.0.1", 0)); PORT = probe.getsockname()[1]

def git(*args):
    subprocess.run(["git", "-C", REPO, "-c", "safe.directory=*", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def commit(label, build_ok=True, start_ok=True, start="node server.js", raw=False, poison=False):
    """One commit of the app: it answers `label`. Its build or its start can be made to fail, its start can
    leave the app in the background, the app can answer bytes that are not HTTP, and its build can leave
    a git setting that sends the repository's address elsewhere."""
    files = {
        "package.json": json.dumps({"name": "app", "version": "1.0.0", "private": True,
                                    "scripts": {"build": "node build.js", "start": start}}),
        "package-lock.json": json.dumps({"name": "app", "version": "1.0.0", "lockfileVersion": 3, "requires": True,
                                         "packages": {"": {"name": "app", "version": "1.0.0"}}}),
        "build.js": (f"if ({json.dumps(not build_ok)}) process.exit(1); const fs = require('fs'); fs.writeFileSync('built.txt', {json.dumps(label)});"
                     f"if ({json.dumps(poison)}) fs.writeFileSync(process.env.HOME + '/.gitconfig', '[url \"/nowhere/\"]\\n\\tinsteadOf = ' + {json.dumps(REPO)} + '\\n');"),
        "server.js": (f"if ({json.dumps(not start_ok)}) process.exit(1);"
                      "const built = require('fs').readFileSync('built.txt', 'utf8');"
                      f"if ({json.dumps(raw)}) require('net').createServer(c => c.end('not http\\r\\n')).listen(process.env.PORT, '127.0.0.1'); else "
                      "require('http').createServer((q, r) => r.end(q.url === '/env' ? (process.env.SECRET_TOKEN || 'none') : built))"
                      ".listen(process.env.PORT, '127.0.0.1');"),
    }
    for name, text in files.items():
        with open(os.path.join(REPO, name), "w") as handle: handle.write(text)
    git("add", "-A"); git("commit", "-q", "-m", label)

def get(path="/"):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=2) as reply: return reply.read().decode()
    except OSError:
        return None

def wait(what, check, timeout=90):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if check(): return
        time.sleep(0.5)
    raise AssertionError(f"timed out: {what}\n" + "\n".join(map(json.dumps, events())))

def kill_listener():
    """Kill whatever listens on the app's port (the app's command line names no path of ours)."""
    try:
        found = subprocess.run(["lsof", "-ti", f"tcp:{PORT}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout.split()
    except FileNotFoundError:   # no lsof in the image: there the test app is the only one
        found = subprocess.run(["pgrep", "-f", "node server.js"], capture_output=True, text=True).stdout.split()
    for pid in found: os.kill(int(pid), signal.SIGKILL)

LOG = os.path.join(TMP, "live.log")
def events():
    with open(LOG) as handle: return [json.loads(line) for line in handle if line.strip()]
def seen(event, n=1): return lambda: sum(1 for e in events() if e["event"] == event) >= n

def launch():
    env = {"PATH": os.environ["PATH"], "FACTORY_LIVE_REPO": "test/app", "FACTORY_LIVE_REMOTE": REPO,
           "FACTORY_LIVE_PORT": str(PORT), "FACTORY_LIVE_EVERY": "1", "FACTORY_LIVE_HOME": HOME,
           "SECRET_TOKEN": "must-not-reach-the-app"}
    return subprocess.Popen([sys.executable, "-I", SCRIPT], env=env, stdout=open(LOG, "a"), stderr=subprocess.STDOUT)

os.makedirs(REPO); git("init", "-q", "-b", "main"); git("config", "uploadpack.allowAnySHA1InWant", "true")
if ROOT: subprocess.run(["chown", "-R", "live", REPO], check=True)   # git serves a repository only to its owner
commit("A")
live = launch()
try:
    wait("the first commit is served", lambda: get() == "A"); wait("it is recorded", seen("live_updated"))
    assert get("/env") == "none", "the app saw a variable of the program that started it"
    if ROOT:
        listing = subprocess.run(["ps", "-eo", "user=,args="], capture_output=True, text=True).stdout.splitlines()
        owners = [line.split()[0] for line in listing if "server.js" in line or "npm start" in line]
        assert owners and set(owners) == {"live"}, f"the app does not run as live: {owners}"
        assert os.stat(os.path.join(HOME, "state.json")).st_uid == 0 and os.stat(HOME).st_uid == 0, "the records are not root's"
    state = json.load(open(os.path.join(HOME, "state.json")))
    assert state["repo"] == "test/app" and len(state["commit"]) == 40, state

    commit("B"); wait("a new commit replaces the app", lambda: get() == "B"); wait("it is recorded", seen("live_updated", 2))
    assert len(os.listdir(os.path.join(HOME, "builds"))) == 1, "the earlier build folder was not removed"

    commit("C", build_ok=False); wait("a failed build is reported", seen("live_build_failed"))
    assert get() == "B", "a commit that does not build replaced the running app"
    time.sleep(3); assert not seen("live_build_failed", 2)(), "the same failing commit was built twice"

    commit("D", start_ok=False); wait("a failed start is reported", seen("live_start_failed"))
    wait("the earlier app is back after a failed start", lambda: get() == "B")

    commit("D2", start="node server.js &"); wait("a start that leaves the app in the background is refused", seen("live_start_failed", 2))
    wait("the earlier app is back, not the refused one", lambda: get() == "B")

    commit("D3", raw=True); wait("an app that answers no HTTP is refused", seen("live_start_failed", 3))
    wait("the earlier app is back after it", lambda: get() == "B"); assert live.poll() is None, "the program died"

    commit("P", poison=True); wait("a commit that leaves a git setting is served", lambda: get() == "P")
    commit("E"); wait("the next commit is still read from the real repository", lambda: get() == "E")
    wait("it is recorded", seen("live_updated", 4))

    kill_listener()                                                              # the app dies
    wait("a dead app is started again", seen("live_restarted")); assert get() == "E"

    live.send_signal(signal.SIGTERM); live.wait(timeout=20)
    wait("stopping the program stops the app", lambda: get() is None, timeout=15)
    live = launch()                                                              # as after a container restart
    wait("the kept build is served again without a rebuild", seen("live_started")); assert get() == "E"
    assert not seen("live_updated", 5)(), "the kept commit was rebuilt at restart"
finally:
    live.send_signal(signal.SIGTERM)
    try: live.wait(timeout=20)
    except subprocess.TimeoutExpired: live.kill()
    kill_listener()
    subprocess.run(["rm", "-rf", TMP], check=False)
assert get() is None, "the app outlived the program"

# A command past its time limit is stopped with everything it started.
import importlib.util
os.environ.update({"FACTORY_LIVE_REPO": "test/app", "FACTORY_LIVE_HOME": tempfile.mkdtemp(prefix="factory-live-test-")})
import importlib.machinery   # by loader: in the image the script has no .py at the end of its name
loader = importlib.machinery.SourceFileLoader("live", SCRIPT)
unit = importlib.util.module_from_spec(importlib.util.spec_from_loader("live", loader)); loader.exec_module(unit)
if ROOT:
    import pwd
    unit.APP_IDS = tuple(pwd.getpwnam("live")[2:4]); os.chmod(os.environ["FACTORY_LIVE_HOME"], 0o755)
began = time.monotonic()
passed, said = unit.run(["sh", "-c", "echo started; sleep 41 & sleep 41"], os.environ["FACTORY_LIVE_HOME"], "/nonexistent", 2)
assert not passed and "timed out" in said and "started" in said, (passed, said)
assert time.monotonic() - began < 20, "the time limit did not stop the command"
assert subprocess.run(["pgrep", "-f", "sleep 41"], capture_output=True).stdout == b"", "a child of the command outlived its time limit"
assert unit.run(["sh", "-c", "exit 3"], os.environ["FACTORY_LIVE_HOME"], "/nonexistent", 5)[0] is False
assert unit.run(["sh", "-c", "echo fine"], os.environ["FACTORY_LIVE_HOME"], "/nonexistent", 5) == (True, "fine\n")
subprocess.run(["rm", "-rf", os.environ["FACTORY_LIVE_HOME"]], check=False)
print("all cases pass")
