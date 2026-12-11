#!/usr/bin/env python3
"""Keep Archon, GitHub and Slack in step for the owner, every 60 seconds.

Archon leaves two kinds of question on a ticket once a stage has ended: triage's questions on a
vague issue, and the merge question of the land gate. It shows them in its console and, with the
item tracker on, as a comment on the issue. It does not read a reply on the issue, it sends
nothing to Slack for them (chat notices cover paused runs only), and GitHub does not notify the
owner of comments posted with their own account. This loop fills those gaps.

Announce. Each open question is announced once in the factory's Slack channel, with its text and
where to answer. So is everything else that waits for the owner and that Archon tells nobody
about: a ticket that stopped on a failure or halfway, a run that lost its process after a restart,
a wait for the Claude usage limit, a stage that could not start.

Landings. A change the factory merges by itself asks nothing, so nothing above would tell the
owner. Each merge made by a land stage is announced once, with the pull request, what the stage
said of it and, when the product check left one on the pull request, its picture.

Merges. When the owner merges or closes the pull request on GitHub instead of answering the merge
question in Archon, this loop answers for them:

- merged on GitHub: `land`. The land stage finds the change already merged and ends `landed`,
  so the steps after a merge run as usual (landed check, discoveries, closing the item).
- closed on GitHub without a merge, and still closed two minutes later: `drop`, and the item ends.
- still open: nothing; the question keeps waiting.

When the answer settles the question but Archon starts no land stage (it hands the stage the
question's checkout, which a cleanup of merged branches may already have removed), it starts a
fresh land stage on the item itself, with the question's inputs.

Clarifying questions. Triage asks the owner questions when an issue is too vague (see the
factory's triage rule, config/policy/triage.md). This loop carries the answers both ways:

- issue to Archon: the owner's comments placed after the question on the issue answer it. A reply
  whose first line is one of the question's options and nothing else (build, split, reshape, drop)
  chooses it; any other reply is an answer in the owner's own words, which starts triage again
  with it and with the questions it replies to. Each comment is sent once.
- Archon to issue: an answer given in Slack or in the console is copied onto the issue, so the
  issue keeps the whole conversation.

Each answer it gives says where it came from (`--as forge-sync`, `--as github-issue`).
scripts/factory-entrypoint.sh starts it next to the Archon server, in the same container.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone

CLI = ["bun", "--cwd", "/app/packages/cli", "src/cli.ts"]
EVERY_SECONDS = 60
RETRY_SECONDS = 600
MERGE_QUESTIONS = (":landgate", ":land")
CLARIFY_QUESTIONS = (":triage",)
TRIAGE_OPTIONS = ("build", "split", "reshape", "drop")
# The reserved option of an ask: an answer in the owner's own words, which needs text.
OWN_WORDS = "other"
LAND = "dynamous-community/archon-software-factory:land"
LAND_INPUTS = ("item", "change", "land_on", "noticed")
# The factory's land policy (config/policy/land.md). scripts/apply-policies.py gives it to every land
# stage a binding starts; the one started here gets it the same way.
LAND_POLICY = "/opt/factory/policy/land.md"
# The models of each role (see config/factory-run-config.yaml), copied into the data volume.
RUN_CONFIG = "/.archon/factory-run-config.yaml"
ARCHON_CONFIG = "/.archon/config.yaml"
# What this loop has already announced, kept across restarts.
STATE_FILE = "/.archon/factory-sync-state.json"
CONSOLE = "http://127.0.0.1:3000/console/p/{codebase}/needs-you"
# The console that address opens (FACTORY_CONSOLE in docker-compose.yml): Kalvis reads the same
# address as Archon's own console.
CONSOLE_NAME = "Kalvis" if os.environ.get("FACTORY_CONSOLE") == "kalvis" else "Archon"
# Owner and repository hold only what GitHub allows in a name: the address goes into Slack links.
PULL_REQUEST = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pull/(\d+)$")
ISSUE_ITEM = re.compile(r"^issue-(\d+)$")
# The only GitHub account whose comments count as answers.
OWNER = (os.environ.get("GITHUB_ALLOWED_USERS") or "").split(",")[0].strip()
FROM_ISSUE = "github-issue"
OWN_NAMES = {"forge-sync", FROM_ISSUE}
ANSWER_MARKER = "<!-- factory-answer: {ref} -->"
ASK_MARKER = "<!-- archon-item-ask: {id} -->"
# What the item tracker and this loop put in their own comments. They post with the owner's
# token, so the author alone does not tell them from the owner's replies.
FACTORY_MARKERS = ("<!-- archon-item-", "<!-- factory-answer:", "<!-- software-factory:", "<!-- factory:seen")
# A merge is announced for this long after it happened: a restart or a Slack outage inside that
# time still tells, and an older merge is never dug up.
LANDED_WINDOW_SECONDS = 7200
LANDED_RUNS = 20
# The comment the product check writes on a pull request with a picture of the change
# (config/policy/product.md), and the only address a picture in it may have: a file Archon stored
# in that repository. Slack is given nothing else to fetch.
SEEN_MARKER = "<!-- factory:seen -->"
PICTURE = re.compile(r"!\[[^\]]*\]\(https://github\.com/([^/\s]+/[^/\s]+)/blob/([0-9a-f]{40})/"
                     r"([0-9a-f]{64}\.(?:png|jpe?g|gif|webp))\?raw=true\)")
# How long the tracker may take to post a question on its issue before this loop concludes
# that the tracker is off.
TRACKER_GRACE_SECONDS = 180
# The pack's last stages: a ticket that rests after one of them, with nothing failed, has ended.
LAST_STAGES = (":close", ":discoveries", ":landed")
QUIET_OUTCOMES = (None, "none", "reshape", "dropped")
# A pull request closed and reopened at once (to run its checks again) is not a refusal.
CLOSED_GRACE_SECONDS = 120
VIA = {"slack": "Slack", "api": "the Archon console", "web": "the Archon console",
       "manage_run": "the chat", "attention_tool": "the chat", "cli": "the command line"}
# A Slack message is read on a phone: a few lines, each cut at this length.
SLACK_LINE_LIMIT = 200
SLACK_QUESTIONS = 5
# The heading the pack's triage puts before its open questions in an ask's context.
QUESTIONS_HEADING = "What has to be decided before it can be planned:"
ANSWER_TEXT_LIMIT = 6000
# What else waits for the owner without anyone being told, and how the announcement names it.
# A paused run (`attention` with a run, `awaiting_response`) is left out: Archon's own chat
# notices cover those.
TROUBLES = {
    "stopped": "stopped, and nothing follows",
    "owner_lost": "lost the process that was running it",
    "usage_limit": "is waiting for the Claude usage limit",
    "refused_start": "could not start its next stage",
    "preparation_lost": "lost the start of its next stage",
    "unreadable_start": "has a queued start Archon cannot read",
    "unreadable": "has a run Archon cannot read",
    "overdue_wait": "has waited past its deadline",
    "no_waker": "has work waiting and nothing to wake it",
}


def log(**fields):
    fields = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **fields}
    print(json.dumps(fields), flush=True)


def run_json(args):
    done = subprocess.run(args, capture_output=True, text=True, timeout=180)
    if done.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:6])} exited {done.returncode}: {done.stderr.strip()[-300:]}")
    return json.loads(done.stdout)


def attention_items():
    """Everything that waits for someone, in every project."""
    return run_json(CLI + ["workflow", "attention", "--all", "--json"]).get("items", [])


def is_quiet_end(item):
    """A ticket that rests after one of the pack's last stages with nothing failed: the owner
    chose `reshape` or `drop`, or it landed and nothing was noticed. It is an end, not a trouble."""
    stopped = item.get("stoppedIn") or {}
    return (item.get("kind") == "stopped" and not item.get("failed")
            and stopped.get("workflow", "").endswith(LAST_STAGES)
            and stopped.get("outcome") in QUIET_OUTCOMES)


def is_ask(item):
    """A question a finished stage left on its ticket."""
    return item.get("ref", "").startswith("ask:")


def asked_in(question, workflows):
    return (question.get("askedIn") or {}).get("workflow", "").endswith(workflows)


def issue_of(question):
    """(repo, number) when the question's item is a GitHub issue: project key arnocho/palette-lab
    is the repository, item key issue-3 its issue 3."""
    match = ISSUE_ITEM.match((question.get("item") or {}).get("key") or "")
    project = (question.get("project") or {}).get("key")
    return (project, match.group(1)) if match and project else None


def project_path(key):
    """The registered checkout of a project: Archon resolves the project of an answer from it."""
    projects = run_json(CLI + ["project", "list", "--json"]).get("projects", [])
    return next(p["default_cwd"] for p in projects if p.get("key") == key)


def answer(question, option, text, who="forge-sync"):
    """Answer an ask: with `option`, choose it; without, answer in the owner's own words.

    Returns Archon's reply when the answer is recorded, else None. The reply says what the answer
    started: `notStarted` lists a next stage Archon refused to start, `nothingStarted` is set when
    no stage follows. The text goes as `--text=...`: a text that starts with "-" is refused as a
    separate argument."""
    cwd = project_path(question["project"]["key"])
    done = subprocess.run(
        CLI + ["workflow", "answer", "--ref", question["ref"], "--choose", option or OWN_WORDS,
               f"--text={text}", "--as", who, "--cwd", cwd, "--json"],
        capture_output=True, text=True, timeout=180,
    )
    try:  # with --json the reply is one indented JSON document, alone on stdout
        reply = json.loads(done.stdout)
    except ValueError:
        reply = {}
    if not isinstance(reply, dict):
        reply = {}
    recorded = done.returncode == 0
    log(event="answered" if recorded else "answer_failed", ref=question["ref"],
        item=question["item"]["key"], option=option or OWN_WORDS,
        next_stage=("refused" if reply.get("notStarted") else "none" if reply.get("nothingStarted") else "started")
        if recorded else None,
        detail=(done.stdout or done.stderr).strip()[-300:])
    return (reply or {"ok": True}) if recorded else None


# Merges ---------------------------------------------------------------------------------------

def asking_inputs(question):
    """The inputs of the run that asked, with what it noticed. A run a binding started keeps its
    inputs in inputs_values; a run started by hand, in inputs. Its result, which the pack hands
    to the land stage as `noticed`, is in asks_result."""
    run = run_json(CLI + ["workflow", "get", question["askedIn"]["runId"], "--json"])
    metadata = run.get("metadata") or {}
    for key in ("inputs_values", "inputs"):
        inputs = metadata.get(key) or {}
        change = inputs.get("change")
        if isinstance(change, str) and PULL_REQUEST.match(change.strip()):
            try:
                result = json.loads(metadata.get("asks_result") or "{}")
            except (TypeError, ValueError):
                result = {}
            noticed = result.get("noticed") if isinstance(result, dict) else None
            return {**inputs, "noticed": json.dumps(noticed if isinstance(noticed, list) else [])}
    return None


def land_started_since(question, since):
    cwd = project_path(question["project"]["key"])
    runs = run_json(CLI + ["workflow", "runs", "--item", question["item"]["key"], "--cwd", cwd, "--json"])
    started = any(r.get("workflow") == LAND and (r.get("startedAt") or "") >= since for r in runs.get("runs", []))
    # A start that waits (for the two-run limit, or for its host's next pass) counts as started.
    waiting = (runs.get("queued") or []) + (runs.get("held") or [])
    return started or any(isinstance(w, dict) and w.get("workflow") == LAND for w in waiting)


def start_land(question, inputs, text):
    """Start a fresh land stage on the item, with the asking run's inputs and the answer."""
    cwd = project_path(question["project"]["key"])
    with tempfile.TemporaryDirectory() as folder:
        args = CLI + ["workflow", "run", LAND, "--item", question["item"]["key"], "--cwd", cwd, "--detach",
                      "--config", RUN_CONFIG,
                      "--input", f"answers=land: {text}"]
        for name in LAND_INPUTS:
            path = f"{folder}/{name}.txt"
            with open(path, "w") as handle:
                handle.write(inputs.get(name) or "")
            args += ["--input-file", f"{name}={path}"]
        if os.path.isfile(LAND_POLICY):
            args += ["--input", f"land_policy={LAND_POLICY}"]
        done = subprocess.run(args, capture_output=True, text=True, timeout=180)
    log(event="land_started" if done.returncode == 0 else "land_start_failed", item=question["item"]["key"],
        detail=(done.stdout or done.stderr).strip()[-300:])
    return done.returncode == 0


def seconds_since(moment):
    """Seconds since a GitHub timestamp; 0 when it does not read, so nothing is acted on yet."""
    try:
        then = datetime.fromisoformat((moment or "").replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - then).total_seconds()
    except (ValueError, TypeError, AttributeError):  # also a time with no zone, or not a text
        return 0


def sync_merge(question, state):
    """Answer the merge question from what happened to its pull request. True when answered."""
    ref = question["ref"]
    tried = state["tried"]
    if time.time() - tried.get(ref, 0) < RETRY_SECONDS:
        return False
    inputs = asking_inputs(question)
    if not inputs:
        return False
    repo, number = PULL_REQUEST.match(inputs["change"].strip()).groups()
    pr = run_json(["gh", "pr", "view", number, "-R", repo, "--json", "state,mergedAt,mergedBy,closedAt"])
    if pr["state"] == "MERGED":
        tried[ref] = time.time()
        who = (pr.get("mergedBy") or {}).get("login", "someone")
        text = (f"Merged on GitHub by {who} at {pr['mergedAt']}, outside the Archon console. "
                f"The change is already on its landing branch: record it as landed.")
        since = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        reply = answer(question, "land", text)
        if reply is None:
            return False
        try:
            if not (reply.get("notStarted") or reply.get("nothingStarted")):
                time.sleep(15)
            followed = True
            if reply.get("notStarted") or reply.get("nothingStarted") or not land_started_since(question, since):
                followed = start_land(question, inputs, text)
        except Exception as error:
            log(event="land_check_failed", item=question["item"]["key"], error=str(error)[-300:])
            followed = False
        if not followed:  # the question is answered and gone: say that no land stage followed
            tell(state, f"noland:{ref}",
                 f"*{subject(question)}* is merged on GitHub, but the steps after a merge did not start.\n"
                 f"<{console_of(question)}|See it in {CONSOLE_NAME}>")
        return True
    elif pr["state"] == "CLOSED" and seconds_since(pr.get("closedAt")) >= CLOSED_GRACE_SECONDS:
        tried[ref] = time.time()
        return answer(question, "drop",
                      f"Pull request #{number} was closed on GitHub without a merge at {pr['closedAt']}.") is not None
    return False


# Clarifying questions -------------------------------------------------------------------------

def issue_comments(repo, number):
    done = subprocess.run(
        ["gh", "api", f"repos/{repo}/issues/{number}/comments", "--paginate",
         "--jq", ".[] | {id, created_at, body, login: .user.login}"],
        capture_output=True, text=True, timeout=120,
    )
    if done.returncode != 0:
        raise RuntimeError(f"comments of {repo}#{number}: {done.stderr.strip()[-300:]}")
    return [json.loads(line) for line in done.stdout.split("\n") if line.strip()]


def is_factory_comment(comment):
    return any(marker in comment["body"] for marker in FACTORY_MARKERS)


def owner_replies(comments, question, consumed):
    """The owner's own comments that reply to this question and were not sent yet.

    A reply comes after the comment in which the tracker posted this question: the order of the
    comments on the issue decides, so the clock of this machine plays no part, and a comment
    written before the question (an old "ok", a note left while nothing was asked) never answers
    it. The tracker posts a question some seconds after it opens: until then there is no reply.
    Only when no such comment came after three minutes (tracker off) is a reply a comment newer
    than the question."""
    marker = ASK_MARKER.format(id=question["ref"].split(":", 1)[-1])
    posted = next((i for i, c in enumerate(comments) if c["login"] == OWNER and marker in c["body"]), None)
    if posted is not None:
        after = comments[posted + 1:]
    elif seconds_since(question.get("pausedAt")) < TRACKER_GRACE_SECONDS:
        return []
    else:
        since = (question.get("pausedAt") or "")[:19]
        after = [c for c in comments if since and c["created_at"][:19] > since]
    return [c for c in after
            if c["login"] == OWNER and not is_factory_comment(c) and c["id"] not in consumed]


def reply_as_answer(replies):
    """(option or None, text): a reply whose first line is an option and nothing else chooses it.
    "Drop the border" is a sentence, not the option `drop`. With several replies the newest one
    decides: "drop", then "no wait, build it", is an answer in words."""
    text = "\n\n".join(c["body"].strip() for c in replies)
    lines = replies[-1]["body"].strip().splitlines()
    first = lines[0].strip(" .,:;!`*").lower() if lines else ""
    return (first, text) if first in TRIAGE_OPTIONS else (None, text)


def with_questions(question, text):
    """The owner's reply, followed by the questions it replies to and their proposed answers.

    Archon hands the next triage the answer's text and nothing else from the ask: an "ok" alone
    reaches it without the proposals it accepts, and triage then writes new ones."""
    context = (question.get("context") or "").strip()
    at = context.find(QUESTIONS_HEADING)
    if at < 0:  # the pack changed its wording: send the whole context instead of nothing
        log(event="questions_heading_missing", ref=question.get("ref"))
    asked = context[at + len(QUESTIONS_HEADING):].strip() if at >= 0 else context
    if not asked:
        return text
    return (f"{text}\n\nThis replies to the questions triage asked on the issue. "
            f"Each one came with a proposed answer:\n{asked}")[:ANSWER_TEXT_LIMIT]


def sync_clarify(question, state):
    """Answer triage's question with the owner's reply on the issue. True when answered."""
    issue = issue_of(question)
    ref = question["ref"]
    if not issue or not OWNER or time.time() - state["tried"].get(ref, 0) < RETRY_SECONDS:
        return False
    if issue not in state["watched"]:
        state["watched"].add(issue)
        save_state(state)
    consumed = state["consumed"].setdefault("#".join(issue), [])
    replies = owner_replies(issue_comments(*issue), question, consumed)
    if not replies:
        return False
    option, text = reply_as_answer(replies)
    if not option:
        text = with_questions(question, text)
    if answer(question, option, text, who=FROM_ISSUE) is None:
        if not any(item.get("ref") == ref for item in attention_items()):
            log(event="answered_elsewhere", ref=ref, item=question["item"]["key"])
            return True  # closed in the meantime, in Slack or in the console: nothing failed
        # Archon refused it: try again in ten minutes, and say so once instead of failing in silence.
        state["tried"][ref] = time.time()
        tell(state, f"failed:{ref}",
             f"*{subject(question)}*: your reply on the issue did not reach Archon.\n"
             f"<{console_of(question)}|Answer in {CONSOLE_NAME} instead>")
        return False
    consumed.extend(c["id"] for c in replies)
    save_state(state)
    return True


def echo_answers(repo, number, posted):
    """Copy onto the issue the answers given outside it (Slack, console), once each. True when
    nothing is left to copy."""
    key = f"issue-{number}"
    if not OWNER:
        return True
    cwd = project_path(repo)
    record = run_json(CLI + ["workflow", "runs", "--item", key, "--cwd", cwd, "--json"])
    todo = [a for a in record.get("answers") or []
            if a.get("kind") == "ask" and a.get("ref") and a["ref"] not in posted
            and not a.get("withdrawn")
            and (a.get("by") or {}).get("declared") not in OWN_NAMES]
    if not todo:
        return True
    copied = True
    existing = "\n".join(c["body"] for c in issue_comments(repo, number) if c["login"] == OWNER)
    for a in todo:
        marker = ANSWER_MARKER.format(ref=a["ref"])
        if marker not in existing:
            given = a.get("answer") or {}
            choice = (a.get("chosen") or {}).get("id") or given.get("decision")
            picked = f": `{choice}`" if choice and choice != OWN_WORDS else ""
            body = "\n\n".join(filter(None, [
                f"**Answer given in {VIA.get(a.get('via'), 'Archon')}**{picked}",
                given.get("text") or "",
                marker,
            ]))
            done = subprocess.run(["gh", "issue", "comment", str(number), "-R", repo, "--body-file", "-"],
                                  input=body, capture_output=True, text=True, timeout=120)
            log(event="answer_copied" if done.returncode == 0 else "answer_copy_failed",
                item=key, ref=a["ref"], detail=(done.stdout or done.stderr).strip()[-200:])
            if done.returncode != 0:
                copied = False
                continue
        posted.add(a["ref"])
    return copied


def issues_in_work():
    """Open issues the factory is working on, in every registered GitHub project."""
    found = set()
    for project in run_json(CLI + ["project", "list", "--json"]).get("projects", []):
        repo = project.get("key") or ""
        if "github.com" not in (project.get("repository_url") or ""):
            continue
        listed = run_json(["gh", "issue", "list", "-R", repo, "--label", "in-work", "--state", "open",
                           "--json", "number"])
        found |= {(repo, str(i["number"])) for i in listed}
    return found


# Announce in Slack ----------------------------------------------------------------------------

def slack_channel():
    """The channel `scripts/factory slack` set for notices; None when Slack is not connected."""
    try:
        with open(ARCHON_CONFIG) as handle:
            found = re.search(r"platform:\s*slack\s*\n\s*destination:\s*(\S+)", handle.read())
    except OSError:
        return None
    return found.group(1) if found else None


def slack_post(channel, text, image=None):
    """Post as the factory's bot, with a picture under the text when one is given. The token stays
    in the environment and is never logged."""
    message = {"channel": channel, "text": text, "unfurl_links": False}
    if image:
        message["attachments"] = [{"fallback": "What it looks like", "image_url": image}]
    request = urllib.request.Request(
        "https://slack.com/api/chat.postMessage",
        data=json.dumps(message).encode(),
        headers={"Authorization": f"Bearer {os.environ['SLACK_BOT_TOKEN']}",
                 "Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        reply = json.loads(response.read())
    return reply.get("ok") is True, str(reply.get("error") or "")


def plain(text):
    """Text from a ticket or a stage, made safe for Slack: `<footer>` would read as a link."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def short(text, limit=SLACK_LINE_LIMIT):
    """One line of at most `limit` characters, cut at a word."""
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


TITLES = {}
PUBLIC = {}


def issue_title(repo, number):
    """The issue's title, read once; empty when GitHub does not answer."""
    if (repo, number) not in TITLES:
        try:
            title = run_json(["gh", "issue", "view", str(number), "--repo", repo, "--json", "title"]).get("title")
            TITLES[(repo, number)] = short(title or "", 80)
        except Exception:  # the title is a comfort: the number alone still names the issue
            return ""
    return TITLES[(repo, number)]


def subject(item):
    """How a Slack message names the item: a link to its issue, as `project#12 Its title`."""
    issue = issue_of(item)
    if not issue:
        return (item.get("item") or {}).get("key") or "The factory"
    repo, number = issue
    name = f"{repo.split('/')[-1]}#{number} {issue_title(repo, number)}".strip()
    return f"<https://github.com/{repo}/issues/{number}|{plain(name).replace('|', '/')}>"


def console_of(item):
    codebase = (item.get("project") or {}).get("codebaseId")
    return CONSOLE.format(codebase=codebase) if codebase else "the Archon console"


def trouble_announcement(item):
    """The Slack text of something that waits for the owner and is not a question."""
    kind = item["kind"]
    run = item.get("run") or {}
    stage = run.get("workflow", "").split(":")[-1] or "run"
    lines = []
    if kind == "stopped":
        stopped = item.get("stoppedIn") or {}
        after = stopped.get("workflow", "").split(":")[-1]
        outcome = f" ({stopped['outcome']})" if stopped.get("outcome") else ""
        detail = ((item.get("failed") or {}).get("error") or item.get("summary") or "").strip()
        lines.append(plain(short(f"After {after}{outcome}. {detail}")))
    elif kind == "owner_lost":
        start = item.get("start") or {}
        command = (f"trigger execute {start['requestId']} --host {start['hostId']}" if start
                   else f"workflow resume {run.get('id', '<run id>')} --detach")
        lines.append(f"The {stage} stage was cut, usually by a restart. Resume: `scripts/factory cli {command}`")
    elif kind == "usage_limit":
        lines.append(f"The {stage} stage waits until {item.get('resetAt', 'the reset')}.")
    lines.append(f"<{console_of(item)}|See it in {CONSOLE_NAME}>")
    return "\n".join(filter(None, [f"*{subject(item)}* {TROUBLES[kind]}", *lines]))


def open_questions(question):
    """The lines triage asks the maintainer to settle, without the rest of its context."""
    context = question.get("context") or ""
    at = context.find(QUESTIONS_HEADING)
    if at < 0:
        return []
    lines = [line.strip().lstrip("-•* ").strip() for line in context[at + len(QUESTIONS_HEADING):].split("\n")]
    return [line for line in lines if line]


def announcement(question):
    """The Slack text of one open question, in a few lines: what is asked, and where to answer."""
    issue = issue_of(question)
    stage = (question.get("askedIn") or {}).get("workflow", "").split(":")[-1] or "a stage"
    name = subject(question)
    recommendation = question.get("recommendation") or {}
    if asked_in(question, MERGE_QUESTIONS):
        change = (asking_inputs(question) or {}).get("change", "").strip()
        if not change:
            return f"*{name}* is ready to merge.\n<{console_of(question)}|Answer in {CONSOLE_NAME}>"
        pull = PULL_REQUEST.match(change)
        link = f"<{change}|PR #{pull.group(2)}>" if pull else change
        advice = (f"\nAdvice: `{recommendation['option']}`. {plain(short(recommendation.get('why')))}"
                  if recommendation.get("option") else "")
        return f"*{name}* is ready: merge or close {link} on GitHub.{advice}"
    if asked_in(question, CLARIFY_QUESTIONS) and issue:
        asked = open_questions(question)
        how = f"Reply on the issue (\"ok\" accepts all), or mention me here: `answer issue {issue[1]}: ok`"
        if asked:
            more = [f"• and {len(asked) - SLACK_QUESTIONS} more"] if len(asked) > SLACK_QUESTIONS else []
            return "\n".join([
                f"*{name}*: {len(asked)} question{'s' if len(asked) > 1 else ''} before it is built",
                *[f"• {plain(short(line))}" for line in asked[:SLACK_QUESTIONS]], *more, how])
        verb = re.search(r'recommends "([a-z-]+)"', question.get("message") or "")
        return "\n".join(filter(None, [
            f"*{name}*: triage recommends `{verb.group(1) if verb else 'not building it'}`, nothing is built yet",
            plain(short(recommendation.get("why"))),
            f"Reply on the issue in your own words (`drop` ends it), or mention me here: `answer issue {issue[1]}: …`"]))
    return "\n".join(filter(None, [
        f"*{name}* needs your answer ({stage})",
        plain(short(question.get("message"))),
        f"<{console_of(question)}|Answer in {CONSOLE_NAME}>"]))


def load_state():
    """What is kept across restarts: what was announced, which comments were sent as answers, and
    which issues still wait for an answer to be copied onto them."""
    try:
        with open(STATE_FILE) as handle:
            kept = json.load(handle)
    except (OSError, ValueError):
        kept = {}
    consumed = kept.get("consumed") if isinstance(kept.get("consumed"), dict) else {}
    return {"announced": set(kept.get("announced") or []),
            "consumed": {key: list(ids) for key, ids in consumed.items()},
            "watched": {tuple(issue) for issue in kept.get("watched") or [] if len(issue) == 2}}


def save_state(state):
    temporary = STATE_FILE + ".tmp"
    with open(temporary, "w") as handle:
        json.dump({"announced": sorted(state["announced"]), "consumed": state["consumed"],
                   "watched": sorted(state["watched"])}, handle)
    os.replace(temporary, STATE_FILE)


def tell(state, key, text, image=None):
    """Post `text` in the factory's Slack channel once per `key`; a failed post is tried again
    after ten minutes."""
    if key in state["announced"] or time.time() - state["announce_tried"].get(key, 0) < RETRY_SECONDS:
        return
    channel = slack_channel()
    if not channel or not os.environ.get("SLACK_BOT_TOKEN"):
        return
    state["announce_tried"][key] = time.time()
    try:
        sent, error = slack_post(channel, text, image)
    except Exception as failure:  # the network, or Slack
        sent, error = False, type(failure).__name__
    log(event="announced" if sent else "announce_failed", ref=key, detail=error)
    if sent:
        state["announced"].add(key)
        save_state(state)


def announce(question, state):
    """Tell the owner in Slack about an open question, or about a trouble, once."""
    ref = question["ref"]
    if ref in state["announced"] or time.time() - state["announce_tried"].get(ref, 0) < RETRY_SECONDS:
        return
    try:
        text = announcement(question) if is_ask(question) else trouble_announcement(question)
    except Exception:  # what the text reads could not be fetched: the short form still tells
        text = f"*{subject(question)}* needs you\n<{console_of(question)}|See it in {CONSOLE_NAME}>"
    tell(state, ref, text)


# Landings --------------------------------------------------------------------------------------

def recent_landings():
    """The land stages that merged a change in the last LANDED_WINDOW_SECONDS, in every project,
    by the key each is announced under, and whether every project could be listed."""
    found, complete = {}, True
    for project in run_json(CLI + ["project", "list", "--json"]).get("projects", []):
        cwd = project.get("default_cwd")
        if not cwd:
            continue
        try:
            runs = run_json(CLI + ["workflow", "runs", "--status", "completed", "--limit", str(LANDED_RUNS),
                                   "--cwd", cwd, "--json"]).get("runs", [])
        except Exception as error:  # one project that fails does not hide the others
            log(event="landings_failed", project=project.get("key"), error=str(error)[-300:])
            complete = False
            continue
        for run in runs:
            if (isinstance(run, dict) and run.get("workflow_name") == LAND and run.get("completed_outcome") == "landed"
                    and run.get("id") and 0 < seconds_since(run.get("completed_at")) < LANDED_WINDOW_SECONDS):
                found[f"landed:{run['id']}"] = run
    return found, complete


def is_public(repo):
    """Whether anyone can read a repository, read once. Slack fetches a picture with no token, so
    only a public repository's picture is sent on."""
    if repo not in PUBLIC:
        PUBLIC[repo] = run_json(["gh", "repo", "view", repo, "--json", "visibility"]).get("visibility") == "PUBLIC"
    return PUBLIC[repo]


def picture_of(repo, number):
    """The picture the product check left on a pull request, as an address Slack can fetch; None
    when there is none. Only the factory's own comment counts, and only a file stored in that
    repository: what anyone else writes on the pull request is never sent on."""
    if not is_public(repo):
        return None
    for comment in issue_comments(repo, number):
        if comment.get("login") == OWNER and comment["body"].lstrip().startswith(SEEN_MARKER):
            found = PICTURE.search(comment["body"])
            if found and found.group(1) == repo:
                return f"https://raw.githubusercontent.com/{repo}/{found.group(2)}/{found.group(3)}"
    return None


def landing_announcement(run):
    """The Slack text of a merge the factory made, and its picture when there is one."""
    detail = run_json(CLI + ["workflow", "get", run["id"], "--json"])
    metadata = detail.get("metadata") or {}
    change = next((str(inputs["change"]).strip() for inputs in (metadata.get(key) or {} for key in ("inputs_values", "inputs"))
                   if isinstance(inputs.get("change"), str) and PULL_REQUEST.match(inputs["change"].strip())), None)
    returned = (((detail.get("terminal_record") or {}).get("returns") or {}).get("value") or {})
    said = plain(short(returned.get("summary") or ""))
    if not change:  # a project with no host: there is no pull request to point at
        return "\n".join(filter(None, ["A change is merged.", said])), None
    repo, number = PULL_REQUEST.match(change).groups()
    try:
        title = short(run_json(["gh", "pr", "view", number, "-R", repo, "--json", "title"]).get("title") or "", 80)
    except Exception:  # the title is a comfort: the number alone still names the pull request
        title = ""
    name = f"{repo.split('/')[-1]}#{number} {title}".strip()
    try:
        picture = picture_of(repo, number)
    except Exception:  # the picture is a comfort too
        picture = None
    return "\n".join(filter(None, [f"*<{change}|{plain(name).replace('|', '/')}>* is merged.", said])), picture


def announce_landings(state):
    """Tell the owner once of each merge a land stage made. Returns the keys of the merges that are
    still recent, or None when not every project could be listed: nothing is forgotten then."""
    try:
        landed, complete = recent_landings()
    except Exception as error:
        log(event="landings_failed", error=str(error)[-300:])
        return None
    told = slack_channel() and os.environ.get("SLACK_BOT_TOKEN")
    for ref, run in landed.items():
        if not told or ref in state["announced"] or time.time() - state["announce_tried"].get(ref, 0) < RETRY_SECONDS:
            continue
        try:
            text, picture = landing_announcement(run)
        except Exception as error:  # tried again on the next pass
            log(event="landing_failed", ref=ref, error=str(error)[-300:])
            continue
        tell(state, ref, text, picture)
    return set(landed) if complete else None


# Loop -----------------------------------------------------------------------------------------

def sync_once(state):
    items = attention_items()
    asked = set()
    for question in items:
        if not is_ask(question):
            if question.get("kind") in TROUBLES and not is_quiet_end(question):
                announce(question, state)
            continue
        answered = False
        try:
            if asked_in(question, MERGE_QUESTIONS):
                answered = sync_merge(question, state)
            elif asked_in(question, CLARIFY_QUESTIONS):
                asked.add(issue_of(question))
                answered = sync_clarify(question, state)
        except Exception as error:  # one question that fails does not hold back the others
            log(event="question_failed", ref=question.get("ref"), error=str(error)[-400:])
        if not answered:  # also when its sync failed: the owner still has to hear of it
            announce(question, state)
    landed = announce_landings(state)
    # Forget what is no longer open: its announcement, and the notice of a reply that failed. A
    # merge is forgotten once it is no longer recent, and kept when the merges could not be listed.
    still_open = {item["ref"] for item in items if item.get("ref")}

    def still_wanted(key):
        if key.startswith("landed:"):
            return landed is None or key in landed
        return key.split("failed:", 1)[-1] in still_open

    kept = {key for key in state["announced"] if still_wanted(key)}
    if kept != state["announced"]:
        state["announced"] = kept
        save_state(state)
    # An answered question is copied to its issue on this pass, then the issue is no longer
    # watched for itself: the in-work label keeps it in the list while the factory works on it.
    try:
        in_work = issues_in_work()
    except Exception as error:
        log(event="issues_failed", error=str(error)[-300:])
        in_work = set()
    pending = set()
    for repo, number in in_work | state["watched"]:
        try:
            if not echo_answers(repo, number, state["posted"]):
                pending.add((repo, number))
        except Exception as error:  # an issue that fails does not hold back the others
            log(event="echo_failed", item=f"issue-{number}", error=str(error)[-300:])
            pending.add((repo, number))
    watched = (state["watched"] & asked) | (state["watched"] & pending)
    if watched != state["watched"]:
        state["watched"] = watched
        save_state(state)


def main():
    log(event="started", every_seconds=EVERY_SECONDS, owner=OWNER)
    state = {"tried": {}, "posted": set(), "announce_tried": {}, **load_state()}
    while True:
        try:
            sync_once(state)
        except Exception as error:  # a failed pass is logged and the next one tries again
            log(event="pass_failed", error=str(error)[-400:])
        time.sleep(EVERY_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
