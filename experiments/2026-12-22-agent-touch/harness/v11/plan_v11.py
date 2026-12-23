# Existing tool: shuf (GNU coreutils): it shuffles lines, but not with as many of each arm in every boot, a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan_v11.py <runs per arm> <USD per run> > plan.tsv. Tab-separated: VM, label, task, turns, USD, image, model.
The arm is in the label: c-none-NN is auto-none, c-rule-NN is auto-rule, as v10 names the same two homes; the task is v4's c in both.
batch.py boots an install's rows six at a time, so they are laid out by six: an install has four boots with three runs of each arm, their order
drawn from plan.py's fixed seed, and a fifth with one run more, of auto-rule on installs 1 and 3 and of auto-none on 2 and 4, and the
controls reach and reachenv, both in none's home. So a lost boot costs the arms alike, but for that one run."""
import itertools
import random
import sys

n, usd = int(sys.argv[1]), sys.argv[2]
MODEL, TURNS, ARMS = "claude-sonnet-5-6", {"c": 40, "reach": 6, "reachenv": 6}, ("none", "rule")   # turns: v4's
assert n == 50, "the layout is for 50"
rng = random.Random("agent-touch claude-opus-5-5")
number = [itertools.count() for _ in ARMS]
for vm in (1, 2, 3, 4):
    for x in [*itertools.chain(*(rng.sample([0, 1] * 3, 6) for _ in range(4))), vm % 2, "reach", "reachenv"]:
        task, label = (x, f"{x}-{vm}") if x in TURNS else ("c", f"c-{ARMS[x]}-{next(number[x]):02d}")
        print(vm, label, task, TURNS[task], usd, vm, MODEL, sep="\t")
