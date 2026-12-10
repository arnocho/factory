"""Offline cases for scripts/apply-policies.py, on binding files in a temporary folder. Run: python3 -I tests/test_apply_policies.py scripts/apply-policies.py"""
import importlib.util, json, os, sys, tempfile

spec = importlib.util.spec_from_file_location("ap", sys.argv[1]); ap = importlib.util.module_from_spec(spec); spec.loader.exec_module(ap)
PACK = "dynamous-community/archon-software-factory"
LAND, TRIAGE = "/opt/factory/policy/land.md", "/opt/factory/policy/triage.md"
FAILED = []


def check(name, got, want):
    if got != want:
        FAILED.append(name)
        print(f"FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"ok   {name}")


def folder_with(bindings):
    folder = tempfile.mkdtemp()
    for name, (workflow, inputs) in bindings.items():
        launch = {"workflowName": workflow}
        if inputs is not None:
            launch["inputs"] = inputs
        with open(os.path.join(folder, name + ".json"), "w") as handle:
            json.dump({"binding": {"launch": launch}, "kept": "as it was"}, handle)
    return folder


def inputs_of(folder, name):
    with open(os.path.join(folder, name + ".json")) as handle:
        data = json.load(handle)
    assert data["kept"] == "as it was", "the rest of the binding file changed"
    return data["binding"]["launch"].get("inputs")


def switch(value):
    if value is None:
        os.environ.pop("FACTORY_LAND_GATE", None)
    else:
        os.environ["FACTORY_LAND_GATE"] = value


def bindings():
    return {
        "gate": (f"{PACK}:landgate", {}),
        "gate-no-inputs": (f"{PACK}:landgate", None),
        "land": (f"{PACK}:land", {}),
        "landed": (f"{PACK}:landed", {"other": "x"}),
        "triage": (f"{PACK}:triage", {}),
        "build": (f"{PACK}:stage-build", {"next": "land"}),
        "close": (f"{PACK}:close", {}),
        "own-policy": (f"{PACK}:landgate", {"land_policy": "/mine.md", "land_gate": "shadow"}),
    }


# 1. The switch on: the gate gets the policy and acts on it; land and landed get the policy only.
switch("policy")
folder = folder_with(bindings())
changed, skipped = ap.apply(folder)
check("gate gets policy and switch", inputs_of(folder, "gate"), {"land_policy": LAND, "land_gate": "policy"})
check("gate without inputs", inputs_of(folder, "gate-no-inputs"), {"land_policy": LAND, "land_gate": "policy"})
check("land gets the policy, no switch", inputs_of(folder, "land"), {"land_policy": LAND})
check("landed keeps its other input", inputs_of(folder, "landed"), {"other": "x", "land_policy": LAND})
check("triage as before", inputs_of(folder, "triage"), {"triage_policy": TRIAGE})
check("another stage is untouched", inputs_of(folder, "build"), {"next": "land"})
check("a stage with no rule is untouched", inputs_of(folder, "close"), {})
check("a document chosen by hand stays, the switch is the factory's",
      inputs_of(folder, "own-policy"), {"land_policy": "/mine.md", "land_gate": "policy"})
check("files changed", sorted(changed), ["gate-no-inputs.json", "gate.json", "land.json", "landed.json", "own-policy.json", "triage.json"])
check("nothing skipped", skipped, [])
check("a second pass changes nothing", ap.apply(folder), ([], []))
check("no temporary file is left", [n for n in os.listdir(folder) if not n.endswith(".json")], [])

# 2. The switch back to shadow reaches a gate that was on policy.
switch("shadow")
check("back to shadow: files changed", sorted(ap.apply(folder)[0]), ["gate-no-inputs.json", "gate.json", "own-policy.json"])
check("back to shadow: gate", inputs_of(folder, "gate"), {"land_policy": LAND, "land_gate": "shadow"})

# 3. Anything but the exact word `policy` is the shadow: unset, empty, a typo, another case.
for label, value in (("unset", None), ("empty", ""), ("typo", "polcy"), ("upper case", "POLICY"), ("true", "true")):
    switch(value)
    fresh = folder_with({"gate": (f"{PACK}:landgate", {"land_gate": "policy"})})
    ap.apply(fresh)
    check(f"switch {label} is shadow", inputs_of(fresh, "gate")["land_gate"], "shadow")
switch(" policy\n")
fresh = folder_with({"gate": (f"{PACK}:landgate", {})})
ap.apply(fresh)
check("switch with spaces around is policy", inputs_of(fresh, "gate")["land_gate"], "policy")

# 4. A binding that cannot be read or written does not keep the switch from the others: the gates
#    that sort after it still go back to shadow, and the bad files are named.
switch("shadow")
broken = folder_with({"z-gate": (f"{PACK}:landgate", {"land_gate": "policy"}),
                      "m-inputs-are-a-list": (f"{PACK}:landgate", ["land_gate=policy"]),
                      "y-no-launch": (f"{PACK}:landgate", {})})
with open(os.path.join(broken, "a-not-json.json"), "w") as handle:
    handle.write("{ this is not json")
with open(os.path.join(broken, "b-a-list.json"), "w") as handle:
    json.dump(["not", "a", "binding"], handle)
with open(os.path.join(broken, "y-no-launch.json"), "w") as handle:
    json.dump({"binding": {}, "kept": "as it was"}, handle)
os.chmod(os.path.join(broken, "a-not-json.json"), 0o600)
changed, skipped = ap.apply(broken)
check("a gate after broken files still goes to shadow", inputs_of(broken, "z-gate"), {"land_gate": "shadow", "land_policy": LAND})
check("only the sound gate changed", changed, ["z-gate.json"])
check("the broken files are named", sorted(line.split(":")[0] for line in skipped),
      ["a-not-json.json", "b-a-list.json", "m-inputs-are-a-list.json"])
locked = folder_with({"a-locked": (f"{PACK}:landgate", {"land_gate": "policy"}), "b-gate": (f"{PACK}:landgate", {"land_gate": "policy"})})
os.replace(os.path.join(locked, "a-locked.json"), os.path.join(locked, "a-locked.json.keep"))
os.mkdir(os.path.join(locked, "a-locked.json"))  # a folder under a binding's name: it cannot be opened as a file
changed, skipped = ap.apply(locked)
check("a gate after an unreadable one still goes to shadow", inputs_of(locked, "b-gate")["land_gate"], "shadow")
check("the unreadable one is named", [line.split(":")[0] for line in skipped], ["a-locked.json"])

# 5. main(): with every policy file there, documents and switch are written and it exits 0. With one
#    missing, the documents are held back, the switch is still written, and it exits 1.
there = tempfile.mkdtemp()
for name in ("triage.md", "land.md"):
    open(os.path.join(there, name), "w").close()
ap.DOCUMENTS = {"triage": {"triage_policy": f"{there}/triage.md"}, "landgate": {"land_policy": f"{there}/land.md"}}
switch("policy")
ap.TRIGGERS = folder_with({"gate": (f"{PACK}:landgate", {}), "triage": (f"{PACK}:triage", {})})
check("main with every file: exit code", ap.main(), 0)
check("main with every file: gate", inputs_of(ap.TRIGGERS, "gate"), {"land_policy": f"{there}/land.md", "land_gate": "policy"})
check("main with every file: triage", inputs_of(ap.TRIGGERS, "triage"), {"triage_policy": f"{there}/triage.md"})
os.remove(os.path.join(there, "land.md"))
switch("shadow")
ap.TRIGGERS = folder_with({"gate": (f"{PACK}:landgate", {"land_gate": "policy"}), "triage": (f"{PACK}:triage", {})})
check("main with a file missing: exit code", ap.main(), 1)
check("main with a file missing: the switch is still written, no document", inputs_of(ap.TRIGGERS, "gate"), {"land_gate": "shadow"})
check("main with a file missing: triage gets no document either", inputs_of(ap.TRIGGERS, "triage"), {})
with open(os.path.join(ap.TRIGGERS, "a-bad.json"), "w") as handle:
    handle.write("nope")
open(os.path.join(there, "land.md"), "w").close()
check("main with a broken binding: exit code", ap.main(), 1)

print("FAILED: " + ", ".join(FAILED) if FAILED else "all passed")
sys.exit(1 if FAILED else 0)
