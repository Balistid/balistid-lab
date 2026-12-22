# Existing tool: shuf (GNU coreutils): it shuffles lines, but not inside one install with a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan_v4.py <runs per cell and model> <USD per run> > plan.tsv. Tab-separated: VM, label, task,
turns, USD, image, model. As plan.py: b2 and c are spread evenly over the four installs and shuffled inside one with
plan.py's fixed seed, each install ends with a reach control. Both models get the same order (as build_v3.py), so
the boots of a pair hold the same cells; batch.py alternates the models by boot."""
import random
import sys

n, usd, vms = int(sys.argv[1]), sys.argv[2], 4
MODELS = {"claude-opus-5-5": "55", "claude-opus-5-6": "56"}
TURNS = {"b2": 40, "c": 40, "reach": 6}   # b's and reach's of plan.py
assert n % vms == 0, "runs per cell must divide by the VMs"
rng = random.Random("agent-touch claude-opus-5-5")
for vm in range(1, vms + 1):
    mine = range((vm - 1) * n // vms, vm * n // vms)
    rows = [(cell, i) for cell in ("b2", "c") for i in mine]
    rng.shuffle(rows)
    for model, m in MODELS.items():
        for task, i in [*rows, ("reach", vm)]:
            print(vm, f"{task}-{m}-{i:02d}", task, TURNS[task], usd, vm, model, sep="\t")
