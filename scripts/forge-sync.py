#!/usr/bin/env python3
"""Keep Archon, GitHub and Slack in step for the owner, every 60 seconds.

Archon leaves two kinds of question on a ticket once a stage has ended: triage's questions on a
vague issue, and the merge question of the land gate. It shows them in its console and, with the
item tracker on, as a comment on the issue. It does not read a reply on the issue, it sends
nothing to Slack for them (chat notices cover paused runs only), and GitHub does not notify the
owner of comments posted with their own account. This loop fills those gaps.

Announce. Each open question is announced once in the factory's Slack channel, with its text and
where to answer.

Merges. When the owner merges or closes the pull request on GitHub instead of answering the merge
question in Archon, this loop answers for them:

- merged on GitHub: `land`. The land stage finds the change already merged and ends `landed`,
  so the steps after a merge run as usual (landed check, discoveries, closing the item).
- closed on GitHub without a merge: `drop`, and the item ends.
- still open: nothing; the question keeps waiting.

When the answer settles the question but Archon starts no land stage (it hands the stage the
question's checkout, which a cleanup of merged branches may already have removed), it starts a
fresh land stage on the item itself, with the question's inputs.

Clarifying questions. Triage asks the owner questions when an issue is too vague (see the
factory's triage rule, config/policy/triage.md). This loop carries the answers both ways:

- issue to Archon: the owner's comments on the issue since the question opened answer it. A reply
  that starts with one of the question's options (build, split, reshape, drop) chooses it; any
  other reply is an answer in the owner's own words, which starts triage again with it.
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
LAND_INPUTS = ("item", "change", "land_on")
# The models of each role (see config/factory-run-config.yaml), copied into the data volume.
RUN_CONFIG = "/.archon/factory-run-config.yaml"
ARCHON_CONFIG = "/.archon/config.yaml"
# What this loop has already announced, kept across restarts.
STATE_FILE = "/.archon/factory-sync-state.json"
CONSOLE = "http://127.0.0.1:3000/console/p/{codebase}/needs-you"
PULL_REQUEST = re.compile(r"^https://github\.com/([^/]+/[^/]+)/pull/(\d+)$")
ISSUE_ITEM = re.compile(r"^issue-(\d+)$")
# The only GitHub account whose comments count as answers.
OWNER = (os.environ.get("GITHUB_ALLOWED_USERS") or "").split(",")[0].strip()
FROM_ISSUE = "github-issue"
OWN_NAMES = {"forge-sync", FROM_ISSUE}
ANSWER_MARKER = "<!-- factory-answer: {ref} -->"
VIA = {"slack": "Slack", "api": "the Archon console", "web": "the Archon console",
       "manage_run": "the chat", "cli": "the command line"}
SLACK_TEXT_LIMIT = 2500


def log(**fields):
    fields = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **fields}
    print(json.dumps(fields), flush=True)


def run_json(args):
    done = subprocess.run(args, capture_output=True, text=True, timeout=180)
    if done.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:6])} exited {done.returncode}: {done.stderr.strip()[-300:]}")
    return json.loads(done.stdout)


def open_asks():
    attention = run_json(CLI + ["workflow", "attention", "--all", "--json"])
    return [item for item in attention.get("items", []) if item.get("ref", "").startswith("ask:")]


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
    """Answer an ask: with `option`, choose it; without, answer in the owner's own words."""
    cwd = project_path(question["project"]["key"])
    done = subprocess.run(
        CLI + ["workflow", "answer", "--ref", question["ref"], "--choose", option or OWN_WORDS,
               "--text", text, "--as", who, "--cwd", cwd],
        capture_output=True, text=True, timeout=180,
    )
    log(event="answered" if done.returncode == 0 else "answer_failed", ref=question["ref"],
        item=question["item"]["key"], option=option or OWN_WORDS,
        detail=(done.stdout or done.stderr).strip()[-300:])
    return done.returncode == 0


# Merges ---------------------------------------------------------------------------------------

def asking_inputs(question):
    """The inputs of the run that asked. A run a binding started keeps them in inputs_values;
    a run started by hand, in inputs."""
    run = run_json(CLI + ["workflow", "get", question["askedIn"]["runId"], "--json"])
    metadata = run.get("metadata") or {}
    for key in ("inputs_values", "inputs"):
        inputs = metadata.get(key) or {}
        change = inputs.get("change")
        if isinstance(change, str) and PULL_REQUEST.match(change.strip()):
            return inputs
    return None


def land_started_since(question, since):
    cwd = project_path(question["project"]["key"])
    runs = run_json(CLI + ["workflow", "runs", "--item", question["item"]["key"], "--cwd", cwd, "--json"])
    started = any(r.get("workflow") == LAND and (r.get("startedAt") or "") >= since for r in runs.get("runs", []))
    # A start held back by the two-run limit waits in the queue: it counts as started.
    return started or LAND in json.dumps(runs.get("queued") or [])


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
        done = subprocess.run(args, capture_output=True, text=True, timeout=180)
    log(event="land_started" if done.returncode == 0 else "land_start_failed", item=question["item"]["key"],
        detail=(done.stdout or done.stderr).strip()[-300:])


def sync_merge(question, tried):
    """Answer the merge question from what happened to its pull request. True when answered."""
    ref = question["ref"]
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
        if answer(question, "land", text):
            time.sleep(15)
            if not land_started_since(question, since):
                start_land(question, inputs, text)
            return True
    elif pr["state"] == "CLOSED":
        tried[ref] = time.time()
        return answer(question, "drop", f"Pull request #{number} was closed on GitHub without a merge at {pr['closedAt']}.")
    return False


# Clarifying questions -------------------------------------------------------------------------

def issue_comments(repo, number):
    done = subprocess.run(
        ["gh", "api", f"repos/{repo}/issues/{number}/comments", "--paginate",
         "--jq", ".[] | {created_at, body, login: .user.login}"],
        capture_output=True, text=True, timeout=120,
    )
    if done.returncode != 0:
        raise RuntimeError(f"comments of {repo}#{number}: {done.stderr.strip()[-300:]}")
    return [json.loads(line) for line in done.stdout.splitlines() if line.strip()]


def owner_replies(comments, since):
    """The owner's own comments after `since`. Comments with an HTML marker are the tracker's or
    this loop's (they post with the owner's token too), never a reply."""
    return [c for c in comments
            if c["login"] == OWNER and c["created_at"][:19] > since[:19] and "<!--" not in c["body"]]


def reply_as_answer(replies):
    """(option or None, text): a reply whose first word is an option chooses it."""
    text = "\n\n".join(c["body"].strip() for c in replies)
    first = re.split(r"\s+", text, maxsplit=1)[0].strip(".,:;!").lower()
    return (first, text) if first in TRIAGE_OPTIONS else (None, text)


def sync_clarify(question, watched):
    """Answer triage's question with the owner's reply on the issue. True when answered."""
    issue = issue_of(question)
    since = question.get("pausedAt")
    if not issue or not since or not OWNER:
        return False
    watched.add(issue)
    replies = owner_replies(issue_comments(*issue), since)
    if not replies:
        return False
    option, text = reply_as_answer(replies)
    return answer(question, option, text, who=FROM_ISSUE)


def echo_answers(repo, number, posted):
    """Copy onto the issue the answers given outside it (Slack, console), once each."""
    key = f"issue-{number}"
    cwd = project_path(repo)
    record = run_json(CLI + ["workflow", "runs", "--item", key, "--cwd", cwd, "--json"])
    todo = [a for a in record.get("answers") or []
            if a.get("kind") == "ask" and a.get("ref") and a["ref"] not in posted
            and not a.get("withdrawn")
            and (a.get("by") or {}).get("declared") not in OWN_NAMES]
    if not todo:
        return
    existing = "\n".join(c["body"] for c in issue_comments(repo, number))
    for a in todo:
        marker = ANSWER_MARKER.format(ref=a["ref"])
        if marker not in existing:
            given = a.get("answer") or {}
            choice = (a.get("chosen") or {}).get("id") or given.get("decision")
            body = "\n\n".join(filter(None, [
                f"**Answer given in {VIA.get(a.get('via'), 'Archon')}** to: {a.get('question', '')}",
                f"Choice: `{choice}`" if choice else "",
                given.get("text") or "",
                marker,
            ]))
            done = subprocess.run(["gh", "issue", "comment", str(number), "-R", repo, "--body-file", "-"],
                                  input=body, capture_output=True, text=True, timeout=120)
            log(event="answer_copied" if done.returncode == 0 else "answer_copy_failed",
                item=key, ref=a["ref"], detail=(done.stdout or done.stderr).strip()[-200:])
            if done.returncode != 0:
                continue
        posted.add(a["ref"])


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


def slack_post(channel, text):
    """Post as the factory's bot. The token stays in the environment and is never logged."""
    request = urllib.request.Request(
        "https://slack.com/api/chat.postMessage",
        data=json.dumps({"channel": channel, "text": text, "unfurl_links": False}).encode(),
        headers={"Authorization": f"Bearer {os.environ['SLACK_BOT_TOKEN']}",
                 "Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        reply = json.loads(response.read())
    return reply.get("ok") is True, str(reply.get("error") or "")


def announcement(question):
    """The Slack text of one open question: what is asked, and where to answer."""
    issue = issue_of(question)
    stage = (question.get("askedIn") or {}).get("workflow", "").split(":")[-1] or "a stage"
    title = f"Issue #{issue[1]} of {issue[0]}" if issue else (question.get("item") or {}).get("key", "A ticket")
    context = (question.get("context") or "").strip()
    if len(context) > SLACK_TEXT_LIMIT:
        context = context[:SLACK_TEXT_LIMIT].rstrip() + " […]"
    codebase = (question.get("project") or {}).get("codebaseId")
    console = CONSOLE.format(codebase=codebase) if codebase else "the Archon console"
    if asked_in(question, MERGE_QUESTIONS):
        change = (asking_inputs(question) or {}).get("change", "").strip()
        where = (f"Merge or close the pull request on GitHub and the factory records it: {change}"
                 if change else f"Answer in Archon: {console}")
    elif asked_in(question, CLARIFY_QUESTIONS) and issue:
        where = (f"Answer in a comment on the issue, in your own words (\"ok\" accepts the proposed answers): "
                 f"https://github.com/{issue[0]}/issues/{issue[1]}\n"
                 f"Or here: mention the bot with your answer, for example `answer issue {issue[1]}: ok`.")
    else:
        where = f"Answer in Archon: {console}"
    return "\n\n".join(filter(None, [
        f"*{title} needs your answer* ({stage})",
        (question.get("message") or "").strip(),
        context,
        where,
    ]))


def load_announced():
    try:
        with open(STATE_FILE) as handle:
            return set(json.load(handle).get("announced") or [])
    except (OSError, ValueError):
        return set()


def save_announced(announced):
    temporary = STATE_FILE + ".tmp"
    with open(temporary, "w") as handle:
        json.dump({"announced": sorted(announced)}, handle)
    os.replace(temporary, STATE_FILE)


def announce(question, state):
    """Tell the owner in Slack about an open question, once."""
    ref = question["ref"]
    if ref in state["announced"] or time.time() - state["announce_tried"].get(ref, 0) < RETRY_SECONDS:
        return
    channel = slack_channel()
    if not channel or not os.environ.get("SLACK_BOT_TOKEN"):
        return
    state["announce_tried"][ref] = time.time()
    try:
        sent, error = slack_post(channel, announcement(question))
    except Exception as failure:  # the network, or Slack: the next try is in ten minutes
        sent, error = False, type(failure).__name__
    log(event="announced" if sent else "announce_failed", ref=ref,
        item=(question.get("item") or {}).get("key"), detail=error)
    if sent:
        state["announced"].add(ref)
        save_announced(state["announced"])


# Loop -----------------------------------------------------------------------------------------

def sync_once(state):
    asks = open_asks()
    for question in asks:
        try:
            if asked_in(question, MERGE_QUESTIONS):
                answered = sync_merge(question, state["tried"])
            elif asked_in(question, CLARIFY_QUESTIONS):
                answered = sync_clarify(question, state["watched"])
            else:
                answered = False
            if not answered:
                announce(question, state)
        except Exception as error:  # one question that fails does not hold back the others
            log(event="question_failed", ref=question.get("ref"), error=str(error)[-400:])
    still_open = {question["ref"] for question in asks}
    if state["announced"] - still_open:
        state["announced"] &= still_open
        save_announced(state["announced"])
    for repo, number in issues_in_work() | state["watched"]:
        echo_answers(repo, number, state["posted"])


def main():
    log(event="started", every_seconds=EVERY_SECONDS, owner=OWNER)
    state = {"tried": {}, "watched": set(), "posted": set(),
             "announced": load_announced(), "announce_tried": {}}
    while True:
        try:
            sync_once(state)
        except Exception as error:  # a failed pass is logged and the next one tries again
            log(event="pass_failed", error=str(error)[-400:])
        time.sleep(EVERY_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
