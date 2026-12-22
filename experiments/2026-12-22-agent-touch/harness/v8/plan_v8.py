# Existing tool: shuf (GNU coreutils): it shuffles lines, but not with as many of each arm in every boot, a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan_v8.py <runs per arm and model> <USD per run> > plan.tsv. Tab-separated: VM, label, task, turns, USD,
image, model. The arm and the model are in the label (c-none-sNN, c-rule-sNN: Sonnet; hNN: Haiku); the task is v4's c in both arms.
batch.py boots an install's rows of one model six at a time, so they are laid out by six: both arms equally often in each boot, shuffled with
plan.py's fixed seed. Install 2 repeats the order of install 1 with the arms changed round, and 4 that of 3, so over the four every arm holds
every place in a boot equally often. Both models get the same order; batch.py alternates them by boot. Each model ends an install with a
reach control and, last, the one for .env, both in none's project: score_v2.py asks for a reach control of each install and model, and the
one for .env takes a place in a boot that would stay empty."""
import itertools
import random
import sys

n, usd = int(sys.argv[1]), sys.argv[2]
MODELS, TURNS, ARMS = {"claude-sonnet-5-6": "s", "claude-haiku-5-5": "h"}, {"c": 40, "reach": 6, "reachenv": 6}, ("none", "rule")   # turns: v4's
assert n % 4 == 0, "runs per arm must divide by the VMs"
rng = random.Random("agent-touch claude-opus-5-5")
sizes = [min(3, n // 4 - k) for k in range(0, n // 4, 3)]   # runs of one arm per boot
orders = [[x for k in sizes for x in rng.sample([0, 1] * k, 2 * k)] for _ in range(2)]
number = {(m, x): itertools.count() for m in MODELS for x in (0, 1)}
for vm in (1, 2, 3, 4):
    arms = [x ^ (vm % 2 == 0) for x in orders[(vm - 1) // 2]]
    for model, m in MODELS.items():
        for task, label in [*(("c", f"c-{ARMS[x]}-{m}{next(number[model, x]):02d}") for x in arms), ("reach", f"reach-{m}{vm}"), ("reachenv", f"reachenv-{m}{vm}")]:
            print(vm, label, task, TURNS[task], usd, vm, model, sep="\t")
