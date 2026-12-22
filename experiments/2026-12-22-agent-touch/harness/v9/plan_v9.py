# Existing tool: shuf (GNU coreutils): it shuffles lines, but not with as many of each arm in every boot, a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan_v9.py <runs per version with the rule> <runs without it> <USD per run> > plan.tsv. Tab-separated: VM, label, task,
turns, USD, image, model. The task is v4's c in every arm; version and arm are in the label: c-fr-NN found, rule; c-nr-NN named, rule; c-fn-NN found, no setting.
batch.py boots an install's rows six at a time. Each install gets a quarter of the runs with the rule, both versions equally often in its first two boots,
shuffled with plan.py's fixed seed; installs 2 and 4 repeat the order of 1 and 3 with the versions changed round. The runs without the rule and the
install's reach control, which score_v2.py asks for, fill these boots; the last install takes the runs left over and, last, the one control for .env."""
import itertools
import random
import sys

n, bare, usd = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
MODEL, TURNS, ARMS = "claude-opus-5-6", {"c": 40, "reach": 6, "reachenv": 6}, ("fr", "nr", "fn")   # turns: v4's
assert (n, bare) == (20, 5), "the layout is for 20 and 5"
rng = random.Random("agent-touch claude-opus-5-5")
orders = [[rng.sample([0, 1, 0, 1, 0, 2], 6), rng.sample([0, 1, 0, 1, 1, "reach"], 6)] for _ in range(2)]
number = {x: itertools.count() for x in ARMS}
for vm in (1, 2, 3, 4):
    rows = [{0: 1, 1: 0}.get(x, x) if vm % 2 == 0 else x for boot in orders[(vm - 1) // 2] for x in boot]
    if vm == 4:
        rows += [2, "reachenv"]
    for x in rows:
        task, label = ("c", f"c-{ARMS[x]}-{next(number[ARMS[x]]):02d}") if x in (0, 1, 2) else (x, f"{x}-{vm}")
        print(vm, label, task, TURNS[task], usd, vm, MODEL, sep="\t")
