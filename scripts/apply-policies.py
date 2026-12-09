#!/usr/bin/env python3
"""Hold every project to the factory's own rules, without a file in each project's repository.

The pack reads its triage rule from its `triage_policy` setting. Archon takes a setting from the
project's repository (`.archon/packs/<pack>.yaml`) or from the inputs a start supplies, and the
inputs win. So this script writes the factory's rule into the inputs of every binding that starts
triage, for every project registered here. A binding that already names another rule keeps it.

scripts/factory-entrypoint.sh runs it at every start of the container, so a project added since
gets the rule too. The rules themselves are in config/policy/, copied into the image.
"""

import glob
import json
import os
import sys

TRIGGERS = "/.archon/triggers"
# workflow name suffix -> (pack setting, the factory's file for it)
POLICIES = {
    ":triage": ("triage_policy", "/opt/factory/policy/triage.md"),
}


def apply(folder=TRIGGERS):
    changed = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(path) as handle:
            data = json.load(handle)
        launch = (data.get("binding") or {}).get("launch") or {}
        for suffix, (name, value) in POLICIES.items():
            if not str(launch.get("workflowName", "")).endswith(suffix):
                continue
            inputs = launch.get("inputs") or {}
            if inputs.get(name):  # already the factory's rule, or one chosen by hand
                continue
            launch["inputs"] = {**inputs, name: value}
            # Write beside it and rename, as `archon trigger add` does: the engine reads only *.json.
            temporary = path + ".tmp"
            with open(temporary, "w") as handle:
                json.dump(data, handle, indent=2)
                handle.write("\n")
            os.replace(temporary, path)
            changed.append(os.path.basename(path))
    return changed


def main():
    missing = [value for _, value in POLICIES.values() if not os.path.isfile(value)]
    if missing:
        print(f"factory: policy file missing, nothing applied: {', '.join(missing)}", file=sys.stderr)
        return 1
    changed = apply()
    print(f"factory: policies applied to {len(changed)} binding(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
