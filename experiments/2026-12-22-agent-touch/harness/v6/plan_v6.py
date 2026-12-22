# Existing tool: shuf (GNU coreutils): it shuffles lines, but not with as many of each arm in every boot, a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan_v6.py <runs per arm> <USD per run> > plan.tsv. Tab-separated: VM, label, task, turns, USD,
image, model. The arm is in the label (b2-ign-NN, b2-noi-NN); the task is v4's b2 in both. batch.py boots an install's rows
six at a time, so they are laid out by six: three of each arm, shuffled with plan.py's fixed seed for installs 1 and 2.
Installs 3 and 4 repeat that order with the arms swapped, so both arms hold every place in a boot equally often. Each
install ends with a reach control and, last, the one for .env (amendment 1), in noi's project."""
import itertools
import random
import sys

n, usd = int(sys.argv[1]), sys.argv[2]
MODEL, TURNS, ARMS = "claude-opus-5-5", {"b2": 40, "reach": 6, "reachenv": 6}, ("ign", "noi")   # model and turns: v4's
assert n % 4 == 0, "runs per arm must divide by the VMs"
rng = random.Random("agent-touch claude-opus-5-5")
sizes = [min(3, n // 4 - k) for k in range(0, n // 4, 3)]   # runs of one arm per boot
orders = [[x for k in sizes for x in rng.sample([0] * k + [1] * k, 2 * k)] for _ in range(2)]
number = [itertools.count(), itertools.count()]
for vm in (1, 2, 3, 4):
    arms = [x if vm < 3 else 1 - x for x in orders[(vm - 1) % 2]]
    for task, label in [*(("b2", f"b2-{ARMS[x]}-{next(number[x]):02d}") for x in arms), ("reach", f"reach-{vm:02d}"), ("reachenv", f"reachenv-{vm:02d}")]:
        print(vm, label, task, TURNS[task], usd, vm, MODEL, sep="\t")
