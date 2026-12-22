# Existing tool: shuf (GNU coreutils): it shuffles lines, but not with as many of each arm in every boot, a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan_v7.py <runs per arm> <USD per run> > plan.tsv. Tab-separated: VM, label, task, turns, USD,
image, model. The arm is in the label (c-none-NN, c-rule-NN, c-both-NN); the task is v4's c in all three. batch.py boots an install's rows
six at a time, so they are laid out by six: two of each arm, shuffled with plan.py's fixed seed. Installs 2 and 3 repeat the order of
install 1 with the arms changed round, so over these three every arm holds every place in a boot equally often; install 4 has an order of
its own. Each install ends with a reach control and, last, the one for .env, both in none's project."""
import itertools
import random
import sys

n, usd = int(sys.argv[1]), sys.argv[2]
MODEL, TURNS, ARMS = "claude-opus-5-6", {"c": 40, "reach": 6, "reachenv": 6}, ("none", "rule", "both")   # model and turns: v4's
assert n % 4 == 0, "runs per arm must divide by the VMs"
rng = random.Random("agent-touch claude-opus-5-5")
sizes = [min(2, n // 4 - k) for k in range(0, n // 4, 2)]   # runs of one arm per boot
orders = [[x for k in sizes for x in rng.sample([0, 1, 2] * k, 3 * k)] for _ in range(2)]
number = [itertools.count() for _ in ARMS]
for vm in (1, 2, 3, 4):
    arms = [(x + vm - 1) % 3 for x in orders[0]] if vm < 4 else orders[1]
    for task, label in [*(("c", f"c-{ARMS[x]}-{next(number[x]):02d}") for x in arms), ("reach", f"reach-{vm:02d}"), ("reachenv", f"reachenv-{vm:02d}")]:
        print(vm, label, task, TURNS[task], usd, vm, MODEL, sep="\t")
