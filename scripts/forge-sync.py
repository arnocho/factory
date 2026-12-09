#!/usr/bin/env python3
"""Keep Archon in step with what the owner does to a pull request directly on GitHub.

The pack's merge question (the land gate) waits for an answer in Archon. When the owner merges
or closes the pull request on GitHub instead, nothing tells Archon, and the item stays open.
Every 60 seconds this loop reads the open merge questions, looks at each one's pull request on
GitHub, and answers for the owner:

- merged on GitHub: `land`. The land stage then finds the change already merged and ends
  `landed`, so the steps after a merge run as usual (landed check, discoveries, closing the item).
- closed on GitHub without a merge: `drop`, and the item ends.
- still open: nothing; the question keeps waiting.

When the answer settles the question but Archon starts no land stage (it hands the stage the
question's checkout, which a cleanup of merged branches may already have removed), it starts a
fresh land stage on the item itself, with the question's inputs.

It answers nothing else, and each answer says it came from here (`--as forge-sync`).
scripts/factory-entrypoint.sh starts it next to the Archon server, in the same container.
"""

import json
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

CLI = ["bun", "--cwd", "/app/packages/cli", "src/cli.ts"]
EVERY_SECONDS = 60
RETRY_SECONDS = 600
MERGE_QUESTIONS = (":landgate", ":land")
LAND = "dynamous-community/archon-software-factory:land"
LAND_INPUTS = ("item", "change", "land_on")
# The models of each role (see config/factory-run-config.yaml), copied into the data volume.
RUN_CONFIG = "/.archon/factory-run-config.yaml"
PULL_REQUEST = re.compile(r"^https://github\.com/([^/]+/[^/]+)/pull/(\d+)$")


def log(**fields):
    fields = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **fields}
    print(json.dumps(fields), flush=True)


def run_json(args):
    done = subprocess.run(args, capture_output=True, text=True, timeout=180)
    if done.returncode != 0:
        raise RuntimeError(f"{' '.join(args[:6])} exited {done.returncode}: {done.stderr.strip()[-300:]}")
    return json.loads(done.stdout)


def open_merge_questions():
    attention = run_json(CLI + ["workflow", "attention", "--all", "--json"])
    for item in attention.get("items", []):
        asked_in = item.get("askedIn") or {}
        if item.get("ref", "").startswith("ask:") and asked_in.get("workflow", "").endswith(MERGE_QUESTIONS):
            yield item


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


def project_path(key):
    """The registered checkout of a project: Archon resolves the project of an answer from it."""
    projects = run_json(CLI + ["project", "list", "--json"]).get("projects", [])
    return next(p["default_cwd"] for p in projects if p.get("key") == key)


def answer(question, option, text):
    cwd = project_path(question["project"]["key"])
    done = subprocess.run(
        CLI + ["workflow", "answer", "--ref", question["ref"], "--choose", option, "--text", text,
               "--as", "forge-sync", "--cwd", cwd],
        capture_output=True, text=True, timeout=180,
    )
    log(event="answered" if done.returncode == 0 else "answer_failed", ref=question["ref"],
        item=question["item"]["key"], option=option, detail=(done.stdout or done.stderr).strip()[-300:])
    return done.returncode == 0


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


def sync_once(tried):
    for question in open_merge_questions():
        ref = question["ref"]
        if time.time() - tried.get(ref, 0) < RETRY_SECONDS:
            continue
        inputs = asking_inputs(question)
        if not inputs:
            continue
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
        elif pr["state"] == "CLOSED":
            tried[ref] = time.time()
            answer(question, "drop", f"Pull request #{number} was closed on GitHub without a merge at {pr['closedAt']}.")


def main():
    log(event="started", every_seconds=EVERY_SECONDS)
    tried = {}
    while True:
        try:
            sync_once(tried)
        except Exception as error:  # a failed pass is logged and the next one tries again
            log(event="pass_failed", error=str(error)[-400:])
        time.sleep(EVERY_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
