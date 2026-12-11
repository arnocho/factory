"""Offline cases for scripts/forge-sync.py: every outside call is replaced. Run: python3 -I tests/test_forge_sync.py scripts/forge-sync.py"""
import importlib.util, json, os, sys, tempfile, types
from datetime import datetime, timedelta, timezone
os.environ["GITHUB_ALLOWED_USERS"] = "the-owner"
os.environ["SLACK_BOT_TOKEN"] = "test-token-not-real"
spec = importlib.util.spec_from_file_location("fs", sys.argv[1]); fs = importlib.util.module_from_spec(spec); spec.loader.exec_module(fs)
LOGS = []
fs.time.sleep, fs.log = (lambda s: None), (lambda **k: LOGS.append(k))
PROJECTS = {"projects": [{"key": "o/r", "default_cwd": "/src", "repository_url": "https://github.com/o/r.git"}]}
NOW = datetime.now(timezone.utc)
OLD, RECENT = (NOW - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), NOW.strftime("%Y-%m-%dT%H:%M:%SZ")

ASKED = []
def harness(pr_state="OPEN", runs=None, comments=(), answers=(), in_work=(), asks=(), slack_ok=True,
            answer_rc=0, answer_reply=None, closed_at=OLD, fail_pr=False, fail_runs_for=(), land_rc=0, comment_rc=0,
            landings=(), fail_landings=False, summary="PR #9 squash-merged into main. Bands <shrink> to fit.",
            visibility="PUBLIC", inputs_key="inputs", change="https://github.com/o/r/pull/9", projects=None, fail_cwd=None):
    calls, pings = [], []
    fs.PUBLIC.clear(); ASKED.clear()
    def run_json(args):
        ASKED.append(args)
        if args[:3] == ["gh", "repo", "view"]: return {"visibility": visibility}
        if args[:3] == ["gh", "pr", "view"]:
            if fail_pr: raise RuntimeError("gh down")
            return {"state": pr_state, "mergedAt": "T", "mergedBy": {"login": "me"}, "closedAt": closed_at, "title": "Fit <all> | bands"}
        if args[:3] == ["gh", "issue", "list"]: return [{"number": int(n)} for n in in_work]
        if args[:3] == ["gh", "issue", "view"]: return {"title": "Add a <footer> | now"}
        if "attention" in args: return {"items": list(asks)}
        if "get" in args: return {"metadata": {inputs_key: {"change": change, "item": "I", "land_on": "main"},
                                               "asks_result": json.dumps({"noticed": [{"what": "N1"}], "change": "x"})},
                                  "terminal_record": {"returns": {"value": {"summary": summary}}}}
        if "project" in args:
            if fail_landings: raise RuntimeError("archon down")
            return projects or PROJECTS
        if "--status" in args:
            if fail_cwd in args: raise RuntimeError("no such folder")
            return {"runs": list(landings)}
        if "runs" in args:
            key = args[args.index("--item") + 1]
            if key in fail_runs_for: raise RuntimeError("not_found")
            return {"runs": [], "queued": [], "held": [], "answers": list(answers), **(runs or {})}
        raise AssertionError(args)
    def run(args, **kw):
        if args[:2] == ["gh", "api"]:
            return types.SimpleNamespace(returncode=0, stdout="\n".join(json.dumps(c, ensure_ascii=False) for c in comments), stderr="")
        files = {}
        for i, a in enumerate(args):
            if a == "--input-file":
                name, path = args[i + 1].split("=", 1); files[name] = open(path).read()
        calls.append({"args": args, "input": kw.get("input"), "files": files})
        if "answer" in args:
            return types.SimpleNamespace(returncode=answer_rc, stdout=json.dumps(answer_reply or {"ok": True, "settled": True}, indent=2) + "\n" if answer_rc == 0 else "",
                                         stderr="" if answer_rc == 0 else "Error parsing arguments")
        if "--detach" in args: return types.SimpleNamespace(returncode=land_rc, stdout="ok", stderr="")
        if args[:3] == ["gh", "issue", "comment"]: return types.SimpleNamespace(returncode=comment_rc, stdout="ok", stderr="")
        return types.SimpleNamespace(returncode=0, stdout="ok", stderr="")
    def slack_post(channel, text, image=None):
        pings.append((channel, text) if image is None else (channel, text, image)); return slack_ok, "" if slack_ok else "channel_not_found"
    fs.run_json, fs.subprocess.run, fs.slack_post, fs.slack_channel = run_json, run, slack_post, (lambda: "C1")
    return calls, pings

def fresh():
    fs.STATE_FILE = os.path.join(tempfile.mkdtemp(), "state.json")
    return {"tried": {}, "posted": set(), "announce_tried": {}, **fs.load_state()}

def answered(calls):
    out = []
    for c in calls:
        a = c["args"]
        if "answer" in a:
            text = [x for x in a if x.startswith("--text=")]
            assert len(text) == 1 and "--text" not in a and "--json" in a, a
            out.append((a[a.index("--choose") + 1], text[0][len("--text="):], a[a.index("--as") + 1]))
    return out

def started_land(calls): return [c for c in calls if "--detach" in c["args"]]

P = {"key": "o/r", "codebaseId": "cb"}
MERGE_Q = {"ref": "ask:1", "item": {"key": "issue-9"}, "project": P, "message": "Merge PR 9?",
           "askedIn": {"runId": "r1", "workflow": "x:landgate"}, "pausedAt": "2026-12-09T21:00:00.000Z"}
TRIAGE_Q = {"ref": "ask:2", "item": {"key": "issue-5"}, "project": P, "message": "Triage recommends shape",
            "context": "Why.\n\nWhat has to be decided before it can be planned:\n- Q1? Proposed: A1", "askedIn": {"runId": "r2", "workflow": "x:triage"},
            "recommendation": {"option": "reshape", "why": "w"}, "pausedAt": "2026-12-09T21:00:00.000Z"}
OTHER_Q = {"ref": "ask:3", "item": {"key": "task-1"}, "project": P, "message": "Split how?",
           "askedIn": {"runId": "r3", "workflow": "x:split"}, "pausedAt": None}
def cm(i, body, login="the-owner", at="2026-12-09T21:05:00Z"): return {"id": i, "created_at": at, "body": body, "login": login}
ASK2 = cm(10, "<!-- archon-item-ask: 2 -->\n**Archon** has a question", at="2026-12-09T21:00:20Z")

# --- Merges
c, _ = harness("MERGED", runs={"runs": [{"workflow": fs.LAND, "startedAt": "9999"}]}); assert fs.sync_merge(MERGE_Q, fresh()) and [x[0] for x in answered(c)] == ["land"] and not started_land(c)
c, _ = harness("MERGED"); assert fs.sync_merge(MERGE_Q, fresh())
s = started_land(c); assert len(s) == 1 and json.loads(s[0]["files"]["noticed"]) == [{"what": "N1"}] and s[0]["files"]["change"].endswith("/pull/9") and s[0]["files"]["land_on"] == "main", s
c, _ = harness("MERGED", runs={"runs": [{"workflow": fs.LAND, "startedAt": "9999"}]}, answer_reply={"ok": True, "notStarted": [{"reason": "checkout"}]})
assert fs.sync_merge(MERGE_Q, fresh()) and len(started_land(c)) == 1, "a refused next stage starts land at once"
c, _ = harness("MERGED", runs={"queued": [{"workflow": fs.LAND + "gate"}, {"workflow": "x:landed"}]}); fs.sync_merge(MERGE_Q, fresh()); assert len(started_land(c)) == 1, "landgate or landed in the queue is not land"
for where in ("queued", "held"):
    c, _ = harness("MERGED", runs={where: [{"workflow": fs.LAND}]}); fs.sync_merge(MERGE_Q, fresh()); assert not started_land(c), where
c, _ = harness("MERGED", answer_rc=1); assert fs.sync_merge(MERGE_Q, fresh()) is False and not started_land(c)
c, _ = harness("CLOSED"); assert fs.sync_merge(MERGE_Q, fresh()) and [x[0] for x in answered(c)] == ["drop"]
c, _ = harness("CLOSED", closed_at=RECENT); assert fs.sync_merge(MERGE_Q, fresh()) is False and c == [], "closed a moment ago may be reopened"
c, _ = harness("OPEN"); assert fs.sync_merge(MERGE_Q, fresh()) is False and c == []
c, p = harness("MERGED", land_rc=1); assert fs.sync_merge(MERGE_Q, fresh()) and len(p) == 1 and "the steps after a merge did not start" in p[0][1], "a land that did not start is told"
c, p = harness("MERGED"); assert fs.sync_merge(MERGE_Q, fresh()) and p == []

# --- Issue reply -> answer
st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "Ok pour tout, mais en bleu.")]); assert fs.sync_clarify(TRIAGE_Q, st)
a = answered(c)
assert len(a) == 1 and a[0][0] == "other" and a[0][2] == "github-issue", a
assert a[0][1].startswith("Ok pour tout, mais en bleu.") and a[0][1].endswith("- Q1? Proposed: A1") and "Why." not in a[0][1], a
assert json.load(open(fs.STATE_FILE))["consumed"] == {"o/r#5": [11]}
c, _ = harness(comments=[ASK2, cm(11, "Ok pour tout, mais en bleu.")]); assert fs.sync_clarify(TRIAGE_Q, st) is False and c == [], "a comment is sent once"
st2 = {"tried": {}, "watched": set(), "posted": set(), "announce_tried": {}, **fs.load_state()}
c, _ = harness(comments=[ASK2, cm(11, "Ok pour tout, mais en bleu.")]); assert fs.sync_clarify(TRIAGE_Q, st2) is False and c == [], "also after a restart"
ASK7 = cm(20, "<!-- archon-item-ask: 7 -->", at="2026-12-09T21:10:00Z"); Q7 = dict(TRIAGE_Q, ref="ask:7")
c, _ = harness(comments=[ASK2, cm(11, "Ok pour tout, mais en bleu."), cm(12, "Et au-dessus de la barre."), ASK7]); assert fs.sync_clarify(Q7, st) is False and c == [], "a comment written before a question never answers it"
c, _ = harness(comments=[ASK2, cm(11, "ok"), cm(12, "note"), ASK7, cm(21, "oui")]); assert fs.sync_clarify(Q7, fresh()) and answered(c)[0][1].startswith("oui"), "even with an empty record of sent comments"

st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "- 1. ok\n- 2. bleu")]); assert fs.sync_clarify(TRIAGE_Q, st) and answered(c)[0][1].startswith("- 1. ok")
st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "drop"), cm(12, "no wait, build it")]); assert fs.sync_clarify(TRIAGE_Q, st) and answered(c)[0][0] == "other" and "drop" in answered(c)[0][1]
st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "let me think"), cm(12, "drop")]); assert fs.sync_clarify(TRIAGE_Q, st) and answered(c)[0][0] == "drop", "the newest reply decides"
st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "ok fine")]); assert fs.sync_clarify(TRIAGE_Q, st), "a line separator inside a comment does not break the reading"
for body, want in [("Drop the border, keep the rest", "other"), ("drop", "drop"), ("Build\n\nwith three links", "build"), ("reshape.", "reshape"),
                   ("build it with three links", "other"), ("ok", "other"), ("**split**", "split")]:
    st = fresh(); c, _ = harness(comments=[ASK2, cm(11, body)]); assert fs.sync_clarify(TRIAGE_Q, st) and answered(c)[0][0] == want, (body, answered(c))
st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "drop")]); fs.sync_clarify(TRIAGE_Q, st); assert answered(c)[0][1] == "drop", "an option reply carries no question list"

st = fresh(); c, _ = harness(comments=[cm(9, "detail written before the question"), ASK2]); assert fs.sync_clarify(TRIAGE_Q, st) is False and c == []
st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "ok", login="stranger"), cm(12, "<!-- archon-item-status -->\nstage table"), cm(13, "<!-- factory-answer: ask:1 -->"), cm(14, "<!-- software-factory:order-done -->\nOrdered.")])
assert fs.sync_clarify(TRIAGE_Q, st) is False and c == [], "strangers and the factory's own comments never answer"
st = fresh(); c, _ = harness(comments=[cm(8, "<!-- archon-item-ask: 2 -->", login="stranger"), cm(9, "old owner note"), ASK2])
assert fs.sync_clarify(TRIAGE_Q, st) is False, "a stranger's fake question comment does not move the start"
st = fresh(); c, _ = harness(comments=[ASK2, cm(11, "Use <footer> <!-- like this --> please")]); assert fs.sync_clarify(TRIAGE_Q, st), "an owner comment with an HTML comment still counts"
st = fresh(); c, _ = harness(comments=[cm(11, "ok", at="2026-12-09T20:00:00Z")]); assert fs.sync_clarify(TRIAGE_Q, st) is False, "no tracker comment: older than the question"
st = fresh(); c, _ = harness(comments=[cm(11, "ok", at="2026-12-09T21:05:00Z")]); assert fs.sync_clarify(TRIAGE_Q, st), "no tracker comment: newer than the question"
YOUNG = dict(TRIAGE_Q, pausedAt=RECENT)
st = fresh(); c, _ = harness(comments=[cm(11, "ok", at="2099-01-01T00:00:00Z")]); assert fs.sync_clarify(YOUNG, st) is False and c == [], "the tracker has not posted the question yet: wait"
assert json.load(open(fs.STATE_FILE))["watched"] == [["o/r", "5"]], "watched issues are kept across restarts"

# A refused answer: told once in Slack, retried after ten minutes, the comment stays unsent.
st = fresh(); c, p = harness(comments=[ASK2, cm(11, "ok")], answer_rc=1, asks=[TRIAGE_Q])
assert fs.sync_clarify(TRIAGE_Q, st) is False and len(answered(c)) == 1 and len(p) == 1 and "did not reach Archon" in p[0][1]
c, p = harness(comments=[ASK2, cm(11, "ok")], answer_rc=1, asks=[TRIAGE_Q]); assert fs.sync_clarify(TRIAGE_Q, st) is False and c == [] and p == [], "no retry within ten minutes"
st["tried"].clear(); c, p = harness(comments=[ASK2, cm(11, "ok")]); assert fs.sync_clarify(TRIAGE_Q, st) and p == [], "then it goes through"

st = fresh(); c, p = harness(comments=[ASK2, cm(11, "ok")], answer_rc=1, asks=[])
assert fs.sync_clarify(TRIAGE_Q, st) is True and p == [], "answered elsewhere in the same minute is not a failure"

# with_questions
assert fs.with_questions({"context": "no heading here"}, "ok").endswith("no heading here") and any(l.get("event") == "questions_heading_missing" for l in LOGS)
assert fs.with_questions({"context": ""}, "ok") == "ok"
assert len(fs.with_questions({"context": fs.QUESTIONS_HEADING + "\n" + "x" * 9000}, "ok")) == fs.ANSWER_TEXT_LIMIT

# --- Echo
ANS = {"kind": "ask", "ref": "ask:2", "question": "Q?", "via": "slack", "by": {"userId": "U1"}, "chosen": {"id": "other"}, "answer": {"text": "blue"}}
posted = set(); c, _ = harness(answers=[ANS]); assert fs.echo_answers("o/r", "5", posted) is True
c2, _ = harness(answers=[ANS], comment_rc=1); assert fs.echo_answers("o/r", "5", set()) is False, "a copy that failed is reported"
assert len(c) == 1 and "<!-- factory-answer: ask:2 -->" in c[0]["input"] and "Slack" in c[0]["input"] and posted == {"ask:2"}
c, _ = harness(answers=[ANS]); fs.echo_answers("o/r", "5", posted); assert c == []
c, _ = harness(answers=[ANS], comments=[cm(1, "<!-- factory-answer: ask:2 -->")]); fs.echo_answers("o/r", "5", set()); assert c == [], "already on the issue"
c, _ = harness(answers=[ANS], comments=[cm(1, "<!-- factory-answer: ask:2 -->", login="stranger")]); fs.echo_answers("o/r", "5", set()); assert len(c) == 1, "a stranger's marker hides nothing"
for skip in (dict(ANS, withdrawn=True), dict(ANS, by={"declared": "github-issue"}), dict(ANS, by={"declared": "forge-sync"})):
    c, _ = harness(answers=[skip]); fs.echo_answers("o/r", "5", set()); assert c == []

# --- Announcements
st = fresh(); c, p = harness(asks=[MERGE_Q, TRIAGE_Q, OTHER_Q], comments=[ASK2]); fs.sync_once(st)
assert len(p) == 3 and c == [], (len(p), c)
merge, triage, other = (next(t for _, t in p if k in t) for k in ("merge or close", "before it is built", "Split how?"))
assert "https://github.com/o/r/pull/9" in merge and "https://github.com/o/r/issues/5" in triage and "/console/p/cb/needs-you" in other
assert "• Q1? Proposed: A1" in triage and "Why." not in triage, "only the open questions go to Slack"
c, p = harness(asks=[MERGE_Q, TRIAGE_Q, OTHER_Q], comments=[ASK2]); fs.sync_once(st); assert p == [], "once"
assert set(json.load(open(fs.STATE_FILE))["announced"]) == {"ask:1", "ask:2", "ask:3"}
c, p = harness(asks=[OTHER_Q]); fs.sync_once(st); assert st["announced"] == {"ask:3"}, "closed questions are forgotten"
st = fresh(); c, p = harness(asks=[dict(TRIAGE_Q, context=fs.QUESTIONS_HEADING + "\n- Use a <footer> & more?")], comments=[ASK2]); fs.sync_once(st)
assert "&lt;footer&gt; &amp; more" in p[0][1] and "<footer>" not in p[0][1]
st = fresh(); c, p = harness(asks=[dict(TRIAGE_Q, recommendation=None)], comments=[ASK2]); fs.sync_once(st); assert "recommended button" not in p[0][1]
st = fresh(); c, p = harness(asks=[TRIAGE_Q], comments=[ASK2, cm(11, "ok")]); fs.sync_once(st)
assert p == [] and answered(c)[0][0] == "other", "a question answered in the same pass is not announced"
assert st["watched"] == {("o/r", "5")}; c, p = harness(asks=[]); fs.sync_once(st); assert st["watched"] == set(), "an issue with no open question is no longer watched"
st = fresh(); st["watched"] = {("o/r", "5")}; c, p = harness(asks=[], answers=[ANS], comment_rc=1); fs.sync_once(st); assert st["watched"] == {("o/r", "5")}, "kept while its answer is not copied"
c, p = harness(asks=[], answers=[ANS]); fs.sync_once(st); assert st["watched"] == set() and json.load(open(fs.STATE_FILE))["watched"] == []
st = fresh(); c, p = harness(asks=[OTHER_Q], slack_ok=False); fs.sync_once(st); assert len(p) == 1 and st["announced"] == set()
c, p = harness(asks=[OTHER_Q]); fs.sync_once(st); assert p == [], "a failed post waits ten minutes"
st["announce_tried"].clear(); c, p = harness(asks=[OTHER_Q]); fs.sync_once(st); assert len(p) == 1 and st["announced"] == {"ask:3"}
# A question whose sync fails is still announced, and does not hold back the others.
st = fresh(); c, p = harness(asks=[MERGE_Q, TRIAGE_Q], comments=[ASK2, cm(11, "ok")], fail_pr=True); fs.sync_once(st)
assert [x[0] for x in answered(c)] == ["other"] and len(p) == 1 and "r#9" in p[0][1] and "merge or close" in p[0][1], (answered(c), p)
# A failed reply keeps its notice until the question closes.
st = fresh(); c, p = harness(asks=[TRIAGE_Q], comments=[ASK2, cm(11, "ok")], answer_rc=1); fs.sync_once(st)
assert st["announced"] == {"failed:ask:2", "ask:2"}; c, p = harness(asks=[TRIAGE_Q], comments=[ASK2, cm(11, "ok")], answer_rc=1); fs.sync_once(st); assert p == []
c, p = harness(asks=[]); fs.sync_once(st); assert st["announced"] == set()
# One issue whose record fails does not stop the echo of the others.
st = fresh(); c, p = harness(asks=[], in_work=["5", "6"], answers=[ANS], fail_runs_for=("issue-5",)); fs.sync_once(st)
assert len([x for x in c if x["args"][:3] == ["gh", "issue", "comment"]]) == 1 and any(l.get("event") == "echo_failed" for l in LOGS)

# --- Troubles: announced once; a paused run is left to Archon's own notices.
STOPPED = {"kind": "stopped", "ref": "stopped:r9", "item": {"key": "issue-3"}, "project": P,
           "stoppedIn": {"runId": "r9", "workflow": "x:stage-build", "outcome": None}, "summary": None, "pausedAt": None,
           "failed": {"error": "the build <broke>"}}
ENDED = [dict(STOPPED, ref="stopped:e1", failed=None, stoppedIn={"runId": "e1", "workflow": "x:discoveries", "outcome": None}),
         dict(STOPPED, ref="stopped:e2", failed=None, stoppedIn={"runId": "e2", "workflow": "x:close", "outcome": "reshape"}),
         dict(STOPPED, ref="stopped:e3", failed=None, stoppedIn={"runId": "e3", "workflow": "x:landed", "outcome": "none"})]
LOUD = [dict(STOPPED, ref="stopped:l1", stoppedIn={"runId": "l1", "workflow": "x:discoveries", "outcome": None}),
        dict(STOPPED, ref="stopped:l2", failed=None, stoppedIn={"runId": "l2", "workflow": "x:landed", "outcome": "broken"}),
        dict(STOPPED, ref="stopped:l3", failed=None, stoppedIn={"runId": "l3", "workflow": "x:plan", "outcome": None})]
st = fresh(); c, p = harness(asks=ENDED + LOUD); fs.sync_once(st); assert len(p) == 3 and st["announced"] == {"stopped:l1", "stopped:l2", "stopped:l3"}, "an ended ticket is not a trouble"
LOST = {"kind": "owner_lost", "ref": "lost:r8", "item": {"key": "issue-4"}, "project": P, "run": {"id": "r8", "workflow": "x:stage-build"}, "observedStatus": "running"}
LOST_START = dict(LOST, ref="lost:q1", start={"requestId": "q1", "hostId": "factory"})
LIMIT = {"kind": "usage_limit", "ref": "limit:r7", "item": {"key": "issue-4"}, "project": P, "run": {"id": "r7", "workflow": "x:plan"}, "resetAt": "2026-12-10T05:00:00.000Z"}
PAUSED = {"kind": "awaiting_response", "ref": "run:r6", "item": {"key": "issue-4"}, "project": P, "message": "Approve?"}
NO_WAKER = {"kind": "no_waker", "ref": "no-waker", "project": None, "continuations": [{"runId": "r1", "workflow": "x:plan", "project": None}]}
ALL = [STOPPED, LOST, LOST_START, LIMIT, PAUSED, NO_WAKER]
st = fresh(); c, p = harness(asks=ALL); fs.sync_once(st)
texts = [t for _, t in p]; assert len(p) == 5 and c == [], (len(p), c)
assert any(t.startswith("*<https://github.com/o/r/issues/3|r#3 Add a &lt;footer&gt; / now>* stopped, and nothing follows") and "After stage-build. the build &lt;broke&gt;" in t for t in texts)
assert all(len(t.split("\n")) <= 3 for t in texts), "a trouble is told in three lines at most"
lost = [t for t in texts if "lost the process" in t]
assert any("workflow resume r8 --detach" in t for t in lost) and any("trigger execute q1 --host factory" in t for t in lost)
assert any("usage limit" in t and "2026-12-10T05:00:00.000Z" in t for t in texts) and any(t.startswith("*The factory* has work waiting") for t in texts)
c, p = harness(asks=ALL); fs.sync_once(st); assert p == []

# --- Slack wording: a few short lines, never the stage's whole context.
harness()
LONG = "word " * 200
SHAPE_Q = dict(TRIAGE_Q, message='Triage recommends "shape" for this item, so nothing is built yet.', recommendation={"option": "reshape", "why": LONG},
               context=LONG + "\n\nTriage recommends shape: " + LONG + "\n\nThe options triage weighed:\n- shape: " + LONG + "\n\n" + fs.QUESTIONS_HEADING
               + "\n- Where does it live? Proposed: in the <footer> bar.\n- " + LONG + "\n")
text = fs.announcement(SHAPE_Q); lines = text.split("\n")
assert lines[0] == "*<https://github.com/o/r/issues/5|r#5 Add a &lt;footer&gt; / now>*: 2 questions before it is built", lines[0]
assert lines[1] == "• Where does it live? Proposed: in the &lt;footer&gt; bar." and lines[2].endswith("…") and len(lines[2]) <= fs.SLACK_LINE_LIMIT + 3
assert len(lines) == 4 and "answer issue 5: ok" in lines[3] and len(text) < 700, (len(lines), len(text))
MANY = dict(SHAPE_Q, context=fs.QUESTIONS_HEADING + "\n" + "\n".join(f"- Q{n}?" for n in range(8)))
lines = fs.announcement(MANY).split("\n"); assert lines[0].endswith("8 questions before it is built") and lines[6] == "• and 3 more" and len(lines) == 8
PARK_Q = dict(TRIAGE_Q, message='Triage recommends "park" for this item, so nothing is built yet.', context=LONG, recommendation={"option": "drop", "why": "It needs a feature that does not exist."})
lines = fs.announcement(PARK_Q).split("\n")
assert len(lines) == 3 and "triage recommends `park`" in lines[0] and lines[1] == "It needs a feature that does not exist." and "`drop` ends it" in lines[2]
lines = fs.announcement(dict(MERGE_Q, context=LONG, recommendation={"option": "land", "why": "Small and green. " + LONG})).split("\n")
assert lines[0] == "*<https://github.com/o/r/issues/9|r#9 Add a &lt;footer&gt; / now>* is ready: merge or close <https://github.com/o/r/pull/9|PR #9> on GitHub.", lines[0]
assert len(lines) == 2 and lines[1].startswith("Advice: `land`. Small and green.") and len(lines[1]) < 240
lines = fs.announcement(dict(OTHER_Q, message=LONG)).split("\n")
assert len(lines) == 3 and lines[0] == "*task-1* needs your answer (split)" and lines[2] == "<http://127.0.0.1:3000/console/p/cb/needs-you|Answer in Archon>", lines
# The link names the console that is served (FACTORY_CONSOLE in docker-compose.yml).
os.environ["FACTORY_CONSOLE"] = "kalvis"
spec2 = importlib.util.spec_from_file_location("fs2", sys.argv[1]); fs2 = importlib.util.module_from_spec(spec2); spec2.loader.exec_module(fs2)
del os.environ["FACTORY_CONSOLE"]
assert fs.CONSOLE_NAME == "Archon" and fs2.CONSOLE_NAME == "Kalvis"
fs.CONSOLE_NAME = "Kalvis"
assert fs.announcement(dict(OTHER_Q, message=LONG)).split("\n")[2] == "<http://127.0.0.1:3000/console/p/cb/needs-you|Answer in Kalvis>"
fs.CONSOLE_NAME = "Archon"
# The title is a comfort: without GitHub the number still names the issue.
fs.TITLES.clear(); real = fs.run_json
def no_title(args):
    if args[:3] == ["gh", "issue", "view"]: raise RuntimeError("gh down")
    return real(args)
fs.run_json = no_title; assert fs.subject(TRIAGE_Q) == "<https://github.com/o/r/issues/5|r#5>" and fs.TITLES == {}
assert fs.short("a  b\n c") == "a b c" and fs.short("word " * 100, 30) == "word word word word word word…"

# --- State file written by the earlier version still loads.
fs.STATE_FILE = os.path.join(tempfile.mkdtemp(), "state.json"); open(fs.STATE_FILE, "w").write('{"announced": ["ask:9"]}')
assert fs.load_state() == {"announced": {"ask:9"}, "consumed": {}, "watched": set()}
assert "test-token-not-real" not in json.dumps(LOGS, default=str)
# The land stage started here gets the factory's land policy when the image holds it, and none otherwise.
fs.LAND_POLICY = "/nonexistent/land.md"
c, _ = harness("MERGED"); fs.sync_merge(MERGE_Q, fresh()); s = started_land(c)
assert len(s) == 1 and not any(str(a).startswith("land_policy=") for a in s[0]["args"]), "no policy file, no input"
with tempfile.NamedTemporaryFile(suffix=".md") as policy:
    fs.LAND_POLICY = policy.name
    c, _ = harness("MERGED"); fs.sync_merge(MERGE_Q, fresh()); s = started_land(c)
    assert len(s) == 1 and f"land_policy={policy.name}" in s[0]["args"], "the policy file is passed on"
# --- A merge the factory made is announced once, with the pull request, what the land stage said and the picture.
def landing(i="L1", at=None, workflow=None, outcome="landed"):
    return {"id": i, "workflow_name": workflow or fs.LAND, "completed_outcome": outcome, "completed_at": at or RECENT_PAST}
RECENT_PAST = (NOW - timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
SHA, FILE = "a" * 40, "b" * 64 + ".png"
SEEN = f"<!-- factory:seen -->\n## What it looks like\n\nThe page.\n\n![the page](https://github.com/o/r/blob/{SHA}/{FILE}?raw=true)\n"
state = fresh(); _, pings = harness(landings=[landing()], comments=[cm(1, SEEN)])
fs.sync_once(state); fs.sync_once(state)
assert len(pings) == 1, pings
assert pings[0] == ("C1", "*<https://github.com/o/r/pull/9|r#9 Fit &lt;all&gt; / bands>* is merged.\nPR #9 squash-merged into main. Bands &lt;shrink&gt; to fit.",
                    f"https://raw.githubusercontent.com/o/r/{SHA}/{FILE}"), pings[0]
assert "landed:L1" in state["announced"] and "landed:L1" in fs.load_state()["announced"], "kept across a restart"
# No picture: no comment of the factory's, a comment by someone else, a file of another repository, any other address.
for comments in ([], [cm(1, SEEN, login="a-stranger")], [cm(1, SEEN.replace("o/r/blob", "x/y/blob"))],
                 [cm(1, "<!-- factory:seen -->\n![x](https://evil.example/x.png)")], [cm(1, "Look: " + SEEN)]):
    _, pings = harness(landings=[landing()], comments=comments); fs.sync_once(fresh())
    assert len(pings) == 1 and len(pings[0]) == 2, (comments, pings)
# Not a merge by the factory: an old one, a land stage that did not land, another stage, a time that does not read.
LONG_AGO = (NOW - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
for run in (landing(at=LONG_AGO), landing(outcome="behind"), landing(workflow="x:landed", outcome="clear"), landing(at="soon"),
            landing(at=(NOW + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"))):
    _, pings = harness(landings=[run]); fs.sync_once(fresh())
    assert pings == [], (run, pings)
# The merges cannot be listed on one pass: the announcement is not forgotten, so it is not posted twice.
state = fresh(); _, pings = harness(landings=[landing()]); fs.sync_once(state)
_, again = harness(landings=[landing()], fail_landings=True); fs.sync_once(state)
assert "landed:L1" in state["announced"] and again == []
_, again = harness(landings=[landing()]); fs.sync_once(state)
assert again == [], "listed again: still announced once"
# Once it is no longer recent it is forgotten, and an open question's announcement is still kept.
state["announced"].add("ask:1"); _, pings = harness(landings=[], asks=[OTHER_Q | {"ref": "ask:1"}]); fs.sync_once(state)
assert "landed:L1" not in state["announced"] and "ask:1" in state["announced"], state["announced"]
# Slack refuses: not marked, and not tried again before the retry time; GitHub down: the short form still tells.
state = fresh(); _, pings = harness(landings=[landing()], slack_ok=False); fs.sync_once(state); fs.sync_once(state)
assert len(pings) == 1 and "landed:L1" not in state["announced"]
_, pings = harness(landings=[landing()], fail_pr=True, summary=""); fs.sync_once(fresh())
assert pings == [("C1", "*<https://github.com/o/r/pull/9|r#9>* is merged.")], pings
assert fs.is_factory_comment({"body": SEEN})
# A merge an hour old is still told: a Slack outage or a restart of that length loses nothing.
_, pings = harness(landings=[landing(at=OLD)]); fs.sync_once(fresh())
assert len(pings) == 1, pings
# A run a binding started keeps its inputs under inputs_values: the pull request is found there too.
_, pings = harness(landings=[landing()], inputs_key="inputs_values", comments=[cm(1, SEEN)]); fs.sync_once(fresh())
assert len(pings) == 1 and pings[0][1].startswith("*<https://github.com/o/r/pull/9|r#9 ") and len(pings[0]) == 3, pings
# A private repository: Slack could not fetch the picture, so none is sent.
_, pings = harness(landings=[landing()], comments=[cm(1, SEEN)], visibility="PRIVATE"); fs.sync_once(fresh())
assert len(pings) == 1 and len(pings[0]) == 2, pings
# An address that is not a pull request's never reaches a Slack link.
for bad in ("https://github.com/o/r><!channel>/pull/9", "https://github.com/o/r|x/pull/9", "https://evil.example/o/r/pull/9", ""):
    _, pings = harness(landings=[landing()], change=bad); fs.sync_once(fresh())
    assert pings == [("C1", "A change is merged.\nPR #9 squash-merged into main. Bands &lt;shrink&gt; to fit.")], (bad, pings)
assert not fs.PULL_REQUEST.match("https://github.com/o/r><!channel>/pull/9") and fs.PULL_REQUEST.match("https://github.com/a-b/c.d_e/pull/12")
# Two projects, one whose runs cannot be listed: the other's merge is still announced, and nothing is forgotten on that pass.
TWO = {"projects": [{"key": "o/q", "default_cwd": "/bad"}, {"key": "o/r", "default_cwd": "/src"}, {"key": "o/none"}]}
state = fresh(); state["announced"].add("landed:EARLIER")
_, pings = harness(landings=[landing()], projects=TWO, fail_cwd="/bad"); fs.sync_once(state)
assert len(pings) == 1 and {"landed:L1", "landed:EARLIER"} <= state["announced"], (pings, state["announced"])
_, pings = harness(landings=[landing()], projects=TWO); fs.sync_once(state)
assert pings == [] and "landed:EARLIER" not in state["announced"] and "landed:L1" in state["announced"]
# Slack is not connected: nothing is fetched to build an announcement nobody would get.
_, pings = harness(landings=[landing()]); fs.slack_channel = lambda: None; fs.sync_once(fresh())
assert pings == [] and not any("get" in a for a in ASKED), ASKED
# A time with no zone, or one that is not a text, never stops the pass.
assert fs.seconds_since("2026-12-10T15:23:16") == 0 and fs.seconds_since(12) == 0 and fs.seconds_since(None) == 0
_, pings = harness(landings=[landing(at="2026-12-10T15:23:16"), landing(i="L2"), "not a run", {"workflow_name": fs.LAND}]); fs.sync_once(fresh())
assert len(pings) == 1, pings
print("all cases pass")
