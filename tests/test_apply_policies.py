"""Offline cases for scripts/apply-policies.py, on binding files in a temporary folder. Run: python3 -I tests/test_apply_policies.py scripts/apply-policies.py"""
import importlib.util, json, os, sys, tempfile

spec = importlib.util.spec_from_file_location("ap", sys.argv[1]); ap = importlib.util.module_from_spec(spec); spec.loader.exec_module(ap)
PACK = "dynamous-community/archon-software-factory"
LAND, TRIAGE, COMMON = "/opt/factory/policy/land.md", "/opt/factory/policy/triage.md", "/opt/factory/policy/common.md"
REVIEW, TESTS, PRODUCT = "/opt/factory/policy/review.md", "/opt/factory/policy/tests.md", "/opt/factory/policy/product.md"
PLAN, BUILD = "/opt/factory/policy/plan.md", "/opt/factory/policy/build.md"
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
        "plan": (f"{PACK}:plan", {}),
        "plan-earlier-file": (f"{PACK}:plan", {"plan_policy": COMMON}),
        "build-earlier-file": (f"{PACK}:stage-build", {"build_policy": COMMON}),
        "split": (f"{PACK}:split", None),
        "check": (f"{PACK}:stage-check", {}),
        "check-own-review": (f"{PACK}:stage-check", {"review_policy": "/mine/review.md"}),
        "check-earlier-file": (f"{PACK}:stage-check", {"review_policy": COMMON, "test_policy": COMMON, "product_policy": COMMON}),
        "host": (f"{PACK}:stage-host", {"next": "host"}),
        "close": (f"{PACK}:close", {}),
        "link": (f"{PACK}:link", {}),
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
check("build gets the build policy and keeps its input", inputs_of(folder, "build"), {"next": "land", "build_policy": BUILD})
check("plan gets the plan policy", inputs_of(folder, "plan"), {"plan_policy": PLAN})
check("split gets the common policy", inputs_of(folder, "split"), {"split_policy": COMMON})
check("a plan or a build that held the common policy moves to its own",
      (inputs_of(folder, "plan-earlier-file"), inputs_of(folder, "build-earlier-file")),
      ({"plan_policy": PLAN}, {"build_policy": BUILD}))
check("the check stage gets the review, test and product policies", inputs_of(folder, "check"),
      {"review_policy": REVIEW, "test_policy": TESTS, "product_policy": PRODUCT})
check("a binding that held another of the factory's files follows the table", inputs_of(folder, "check-earlier-file"),
      {"review_policy": REVIEW, "test_policy": TESTS, "product_policy": PRODUCT})
check("a review policy chosen by hand stays, the others are filled", inputs_of(folder, "check-own-review"),
      {"review_policy": "/mine/review.md", "test_policy": TESTS, "product_policy": PRODUCT})
check("the host round gets the common policy", inputs_of(folder, "host"), {"next": "host", "host_policy": COMMON})
check("a stage with no rule is untouched", (inputs_of(folder, "close"), inputs_of(folder, "link")), ({}, {}))
check("no stage gets the land gate's switch but the gate",
      [n for n in bindings() if "land_gate" in (inputs_of(folder, n) or {})], ["gate", "gate-no-inputs", "own-policy"])
check("a document chosen by hand stays, the switch is the factory's",
      inputs_of(folder, "own-policy"), {"land_policy": "/mine.md", "land_gate": "policy"})
check("files changed", sorted(changed), ["build-earlier-file.json", "build.json", "check-earlier-file.json", "check-own-review.json", "check.json",
                                         "gate-no-inputs.json", "gate.json", "host.json", "land.json", "landed.json", "own-policy.json",
                                         "plan-earlier-file.json", "plan.json", "split.json", "triage.json"])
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

# 5. Every file the script names is in config/policy/, which the image copies to /opt/factory/policy.
root = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[1])))
named = sorted({value for settings in ap.DOCUMENTS.values() for value in settings.values()} | {ap.RULINGS})
check("every named file is under /opt/factory/policy", [p for p in named if os.path.dirname(p) != "/opt/factory/policy"], [])
import re
policy_dir = os.path.join(root, "config", "policy")
quoted = sorted({(name, doc) for name in os.listdir(policy_dir) if name.endswith(".md")
                 for doc in re.findall(r"`([a-z-]+\.md)`", open(os.path.join(policy_dir, name)).read())})
check("every policy file a policy points to exists beside it",
      [f"{name} names {doc}" for name, doc in quoted if not os.path.isfile(os.path.join(policy_dir, doc))], [])
check("the plan, the build and the product check point to the design policy",
      [name for name in ("plan.md", "build.md", "product.md") if (name, "design.md") not in quoted], [])
check("every named file exists in config/policy",
      [p for p in named if not os.path.isfile(os.path.join(root, "config", "policy", os.path.basename(p)))], [])
switch("policy")
inspect = folder_with({"inspect": (f"{PACK}:inspect", {})})
ap.apply(inspect)
check("inspect gets the review and test policies", inputs_of(inspect, "inspect"), {"review_policy": REVIEW, "test_policy": TESTS})
moved = folder_with({
    "inspect-earlier": (f"{PACK}:inspect", {"review_policy": COMMON, "test_policy": COMMON}),
    "inspect-own-tests": (f"{PACK}:inspect", {"test_policy": "/mine/tests.md"}),
    "check-own-product": (f"{PACK}:stage-check", {"product_policy": "/mine/product.md"}),
    "neighbour": (f"{PACK}:stage-check", {"review_policy": "/opt/factory/policy-old/x.md"}),
    "dropped": (f"{PACK}:plan", {"plan_policy": COMMON, "review_policy": COMMON, "other_policy": "/mine/other.md", "next": "x"}),
    "not-a-stage": (f"{PACK}:close", {"review_policy": COMMON, "kept": "y"}),
})
ap.apply(moved)
check("inspect that held the common file follows the table", inputs_of(moved, "inspect-earlier"), {"review_policy": REVIEW, "test_policy": TESTS})
check("a test policy chosen by hand on inspect stays", inputs_of(moved, "inspect-own-tests"), {"review_policy": REVIEW, "test_policy": "/mine/tests.md"})
check("a product policy chosen by hand stays", inputs_of(moved, "check-own-product"),
      {"review_policy": REVIEW, "test_policy": TESTS, "product_policy": "/mine/product.md"})
check("a path in a neighbouring folder is one chosen by hand", inputs_of(moved, "neighbour"),
      {"review_policy": "/opt/factory/policy-old/x.md", "test_policy": TESTS, "product_policy": PRODUCT})
check("a factory file the table no longer names for a stage is taken away", inputs_of(moved, "dropped"),
      {"plan_policy": PLAN, "other_policy": "/mine/other.md", "next": "x"})
check("also on a stage the table does not know", inputs_of(moved, "not-a-stage"), {"kept": "y"})

# 5b. The route after a catch-up that found the change different from what was approved
#     (FACTORY_CATCHUP_REREAD): `check` starts the factory's checks, anything else the pack's host round.
def reread(value):
    if value is None:
        os.environ.pop("FACTORY_CATCHUP_REREAD", None)
    else:
        os.environ["FACTORY_CATCHUP_REREAD"] = value


def routed_folder(bindings):
    """name -> (the stage started, its inputs, the stage that ended, its outcome)."""
    folder = tempfile.mkdtemp()
    for name, (stage, inputs, ended, outcome) in bindings.items():
        with open(os.path.join(folder, name + ".json"), "w") as handle:
            json.dump({"binding": {"bindingId": name, "resource": f"pack:github.com/o/r:{stage}", "capacity": 5,
                                   "launch": {"cwd": "/x", "workflowName": f"{PACK}:{stage}", "inputs": inputs}},
                       "on": {"runEnded": {"workflowName": f"{PACK}:{ended}", "outcome": outcome, "inputs": {"item": {"input": "item"}}}},
                       "kept": "as it was"}, handle)
    return folder


def route_of(folder, name):
    with open(os.path.join(folder, name + ".json")) as handle:
        data = json.load(handle)
    assert data["kept"] == "as it was" and data["binding"]["capacity"] == 5 and data["binding"]["bindingId"] == name
    assert data["on"]["runEnded"]["inputs"] == {"item": {"input": "item"}}, "what the binding listens to changed"
    return (data["binding"]["launch"]["workflowName"].rsplit(":", 1)[-1], data["binding"]["resource"],
            data["binding"]["launch"]["inputs"])


def routed_bindings():
    return {
        "after-catchup-changed": ("stage-host", {"host_policy": COMMON}, "catchup", "changed"),
        "after-catchup-ready": ("land", {"land_policy": LAND}, "catchup", "ready"),
        "after-check-approve": ("stage-host", {"host_policy": COMMON}, "stage-check", "approve"),
        "after-fix": ("stage-host", {"host_policy": COMMON}, "stage-build", "built_for_host"),
        "by-hand": ("close", {}, "catchup", "changed"),
    }


HOST = ("stage-host", "pack:github.com/o/r:stage-host", {"host_policy": COMMON})
CHECK = ("stage-check", "pack:github.com/o/r:stage-check", {"review_policy": REVIEW, "test_policy": TESTS, "product_policy": PRODUCT})
reread("check")
routed = routed_folder(routed_bindings())
changed, skipped = ap.apply(routed)
check("reread on: the catch-up that changed starts the checks, with their policies and slots", route_of(routed, "after-catchup-changed"), CHECK)
check("reread on: only that binding changed", (changed, skipped), (["after-catchup-changed.json"], []))
check("reread on: the other host rounds stay", (route_of(routed, "after-check-approve"), route_of(routed, "after-fix")), (HOST, HOST))
check("reread on: an unchanged catch-up still goes to land", route_of(routed, "after-catchup-ready")[0], "land")
check("reread on: a stage chosen by hand stays", route_of(routed, "by-hand")[0], "close")
check("reread on: a second pass changes nothing", ap.apply(routed), ([], []))
for label, value in (("unset", None), ("empty", ""), ("typo", "chek"), ("upper case", "CHECK"), ("true", "true")):
    reread(value)
    back = routed_folder(routed_bindings())
    reread("check"); ap.apply(back); reread(value)
    check(f"reread {label}: back to the pack's host round", (ap.apply(back)[0], route_of(back, "after-catchup-changed")),
          (["after-catchup-changed.json"], HOST))
reread(" check\n")
spaced = routed_folder(routed_bindings())
ap.apply(spaced)
check("reread with spaces around is check", route_of(spaced, "after-catchup-changed"), CHECK)
held = routed_folder(routed_bindings())
check("reread without the documents: the route does not move", (ap.apply(held, documents=False), route_of(held, "after-catchup-changed")),
      (([], []), HOST))
reread(None)

# 5c. The route after a fix the host round sent back for (FACTORY_HOSTFIX_REREAD), on its own switch.
def hostfix(value):
    if value is None:
        os.environ.pop("FACTORY_HOSTFIX_REREAD", None)
    else:
        os.environ["FACTORY_HOSTFIX_REREAD"] = value


hostfix("check")
fixed = routed_folder(routed_bindings())
changed, skipped = ap.apply(fixed)
check("host fix on: the fix starts the checks, with their policies and slots", route_of(fixed, "after-fix"), CHECK)
check("host fix on: only that binding changed", (changed, skipped), (["after-fix.json"], []))
check("host fix on: the catch-up keeps the pack's route, the approval still goes to the host round",
      (route_of(fixed, "after-catchup-changed"), route_of(fixed, "after-check-approve")), (HOST, HOST))
check("host fix on: a second pass changes nothing", ap.apply(fixed), ([], []))
reread("check")
check("both on: the catch-up moves too, the fix stays on the checks",
      (ap.apply(fixed)[0], route_of(fixed, "after-catchup-changed"), route_of(fixed, "after-fix")),
      (["after-catchup-changed.json"], CHECK, CHECK))
hostfix("pack")
check("host fix off again: only the fix goes back", (ap.apply(fixed)[0], route_of(fixed, "after-fix"), route_of(fixed, "after-catchup-changed")),
      (["after-fix.json"], HOST, CHECK))
for label, value in (("unset", None), ("typo", "chek"), ("upper case", "CHECK")):
    hostfix(value)
    other = routed_folder(routed_bindings())
    ap.apply(other)
    check(f"host fix {label}: the pack's host round", route_of(other, "after-fix"), HOST)
hostfix(None)
reread(None)

# 6. main(): with every policy file there, documents and switch are written and it exits 0. With one
#    missing, the documents are held back, the switch is still written, and it exits 1.
there = tempfile.mkdtemp()
for name in ("triage.md", "land.md", "rulings.md"):
    open(os.path.join(there, name), "w").close()
ap.DOCUMENTS = {"triage": {"triage_policy": f"{there}/triage.md"}, "landgate": {"land_policy": f"{there}/land.md"}}
ap.RULINGS = f"{there}/rulings.md"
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
os.remove(os.path.join(ap.TRIGGERS, "a-bad.json"))
check("main is sound again: exit code", ap.main(), 0)
os.remove(os.path.join(there, "rulings.md"))
ap.TRIGGERS = folder_with({"gate": (f"{PACK}:landgate", {})})
check("main without the rulings: exit code", ap.main(), 1)
check("main without the rulings: the documents are still written", inputs_of(ap.TRIGGERS, "gate"),
      {"land_policy": f"{there}/land.md", "land_gate": "shadow"})

print("FAILED: " + ", ".join(FAILED) if FAILED else "all passed")
sys.exit(1 if FAILED else 0)
