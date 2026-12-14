#!/usr/bin/env python3
"""Hold every project to the factory's own rules, without a file in each project's repository.

The pack reads each rule from a setting: `triage_policy` for triage, `land_policy` for the land gate,
the land stage and the landed check, `land_gate` for whether the gate acts on the land policy, and
one policy setting for each other stage (plan, split, build, review, the test check, the product
review, the host round). A stage also reads the file `rulings.md` beside the policy it was given:
the answers already given, which it does not ask again.

The factory's file takes the setting's place: a policy a project names for the same stage in its
own settings file is no longer the one the stage is given. config/policy/common.md, the file for
the stages with no rule of the factory's own, tells the stage to read the project's too.
Archon takes a setting from the project's repository (`.archon/packs/<pack>.yaml`) or from the inputs
a start supplies, and the inputs win. So this script writes the factory's rules into the inputs of
every binding that starts one of those stages, for every project registered here.

- A document (a policy file): a binding that names a document chosen by hand, outside the factory's
  policy folder, keeps it. One that names a file of the factory's follows the table below.
- A switch (`land_gate`): the factory's value replaces what the binding holds, so a change of the
  switch reaches every binding at the next start, in both directions.

The land gate's switch is FACTORY_LAND_GATE in docker-compose.yml: `policy` lets the gate land what
the land policy allows, anything else (or nothing) keeps it a shadow that asks before every merge.

The switch is written whatever else goes wrong: a binding file that cannot be read or written is
left as it is and named, the others still get it, and a missing policy file holds back the
documents only. A gate on `policy` with no land policy named asks every time.

- A route (the stage a binding starts): a change its builder rewrote after the checks approved it
  reaches the land gate unread on two of the pack's routes, and the gate then asks an operator. One is
  the catch-up that differs from what was approved (a change that fell behind its landing branch), the
  other is the fix the host round sent back for (a pull request that conflicts, a failing check). Each
  has a switch in docker-compose.yml, FACTORY_CATCHUP_REREAD and FACTORY_HOSTFIX_REREAD: `check` starts
  the factory's own checks there instead of the host round, so the rewrite is read before the gate;
  anything else (or nothing) keeps the pack's route. A switch moves its binding in both directions at
  the next start, and only together with the documents: the checks never start on a binding that
  still holds the host round's policy.

scripts/factory-entrypoint.sh runs it at every start of the container, so a project added since
gets the rules too. The rules themselves are in config/policy/, copied into the image.
"""

import glob
import json
import os
import sys

TRIGGERS = "/.archon/triggers"
POLICY_DIR = "/opt/factory/policy"
# stage (the workflow's name after the pack's) -> {pack setting: the factory's document for it}
DOCUMENTS = {
    "triage": {"triage_policy": f"{POLICY_DIR}/triage.md"},
    "landgate": {"land_policy": f"{POLICY_DIR}/land.md"},
    "land": {"land_policy": f"{POLICY_DIR}/land.md"},
    "landed": {"land_policy": f"{POLICY_DIR}/land.md"},
    # The stage-* workflows hand each setting on to the stage they include (build; review, the
    # test check, the product review; the host round).
    "plan": {"plan_policy": f"{POLICY_DIR}/plan.md"},
    "stage-build": {"build_policy": f"{POLICY_DIR}/build.md"},
    # The stages with no policy of their own here (split, the host round) get the common one, so
    # that each of them has a policy file in config/policy/ and finds the factory's rulings
    # (rulings.md) beside it.
    "split": {"split_policy": f"{POLICY_DIR}/common.md"},
    "stage-check": {"review_policy": f"{POLICY_DIR}/review.md", "test_policy": f"{POLICY_DIR}/tests.md",
                    "product_policy": f"{POLICY_DIR}/product.md"},
    "stage-host": {"host_policy": f"{POLICY_DIR}/common.md"},
    "inspect": {"review_policy": f"{POLICY_DIR}/review.md", "test_policy": f"{POLICY_DIR}/tests.md"},
}
# The answers already given, which a stage looks for beside the policy it was given.
RULINGS = f"{POLICY_DIR}/rulings.md"


def land_gate():
    """`policy` only when the switch says exactly that: any other value is the shadow."""
    return "policy" if os.environ.get("FACTORY_LAND_GATE", "").strip() == "policy" else "shadow"


def switches():
    """stage -> {pack setting: the factory's value}, read when the script runs."""
    return {"landgate": {"land_gate": land_gate()}}


# (the stage that ended, its outcome) -> the switch that moves its binding, and the stages the binding
# may start: the pack's own, and the one the switch names.
ROUTES = {
    ("catchup", "changed"): ("FACTORY_CATCHUP_REREAD", {"pack": "stage-host", "check": "stage-check"}),
    ("stage-build", "built_for_host"): ("FACTORY_HOSTFIX_REREAD", {"pack": "stage-host", "check": "stage-check"}),
}


def reread(switch):
    """`check` only when the switch says exactly that: any other value is the pack's own route."""
    return "check" if os.environ.get(switch, "").strip() == "check" else "pack"


def routes():
    """(the stage that ended, its outcome) -> the stage its binding starts, read when the script runs."""
    return {key: stages[reread(switch)] for key, (switch, stages) in ROUTES.items()}


def apply_one(path, switched, documents, routed=None):
    """Write the factory's settings into one binding file. True when the file changed."""
    with open(path) as handle:
        data = json.load(handle)
    binding = data.get("binding") or {}
    launch = binding.get("launch")
    if not isinstance(launch, dict):
        return False
    pack, _, stage = str(launch.get("workflowName", "")).rpartition(":")
    # The route: only for the ending the table names, only between the two stages it knows (a
    # stage chosen by hand stays), and only when the documents are written too.
    ended = data.get("on", {}).get("runEnded") if isinstance(data.get("on"), dict) else None
    ended = ended if isinstance(ended, dict) else {}
    key = (str(ended.get("workflowName", "")).rsplit(":", 1)[-1], str(ended.get("outcome", "")))
    to = (routed or {}).get(key)
    moved = False
    if documents and to and pack and stage != to and stage in ROUTES[key][1].values():
        launch["workflowName"] = f"{pack}:{to}"
        # The slots the start waits for are the stage's own (the resource ends with its name).
        resource = binding.get("resource")
        if isinstance(resource, str) and resource.endswith(":" + stage):
            binding["resource"] = resource[: -len(stage)] + to
        stage, moved = to, True
    before = launch.get("inputs") or {}
    if not isinstance(before, dict):
        raise TypeError("its inputs are not an object")
    after = dict(before)
    if documents:
        wanted = DOCUMENTS.get(stage, {})
        # A file of the factory's that the table no longer names for this stage is taken away.
        for name in [n for n, v in after.items()
                     if n.endswith("_policy") and str(v).startswith(POLICY_DIR + "/") and n not in wanted]:
            del after[name]
        for name, value in wanted.items():
            # One chosen by hand stays. One of the factory's own (under POLICY_DIR) follows the
            # table above, so that giving a stage another of the factory's files reaches its bindings.
            if not after.get(name) or str(after[name]).startswith(POLICY_DIR + "/"):
                after[name] = value
    after.update(switched.get(stage, {}))
    if after == before and not moved:
        return False
    if after != before:
        launch["inputs"] = after
    # Write beside it and rename, as `archon trigger add` does: the engine reads only *.json.
    temporary = path + ".tmp"
    with open(temporary, "w") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")
    os.replace(temporary, path)
    return True


def apply(folder=None, documents=True):
    """Every binding file of the folder. Returns the files changed and the files left unread."""
    changed, skipped = [], []
    switched, routed = switches(), routes()
    for path in sorted(glob.glob(os.path.join(TRIGGERS if folder is None else folder, "*.json"))):
        try:
            if apply_one(path, switched, documents, routed):
                changed.append(os.path.basename(path))
        except (OSError, ValueError, TypeError, AttributeError) as error:
            skipped.append(f"{os.path.basename(path)}: {error}")
    return changed, skipped


def main():
    files = sorted({value for settings in DOCUMENTS.values() for value in settings.values()})
    missing = [value for value in files if not os.path.isfile(value)]
    if missing:
        print(f"factory: policy file missing, only the land gate's switch is applied: {', '.join(missing)}",
              file=sys.stderr)
    changed, skipped = apply(documents=not missing)
    if not os.path.isfile(RULINGS):
        print(f"factory: the rulings are missing, no stage will read them: {RULINGS}", file=sys.stderr)
        missing.append(RULINGS)
    for line in skipped:
        print(f"factory: binding left as it is, it could not be read or written: {line}", file=sys.stderr)
    print(f"factory: policies applied to {len(changed)} binding(s), land gate: {land_gate()}, "
          f"after a catch-up that changed: {routes()[('catchup', 'changed')]}, "
          f"after a fix for the host: {routes()[('stage-build', 'built_for_host')]}", file=sys.stderr)
    return 1 if missing or skipped else 0


if __name__ == "__main__":
    sys.exit(main())
