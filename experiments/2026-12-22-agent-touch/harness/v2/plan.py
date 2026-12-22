# Existing tool: shuf (GNU coreutils): it shuffles lines, but not inside one install with a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan.py <model> <VMs> <runs per cell> <USD per run> > plan.tsv. Tab-separated: VM, label,
task, turns, USD. Cell a is a1 to a4 in turn, cell b is b; both are spread evenly over the VMs and shuffled inside one with
a fixed seed, so neither the hour nor the install goes with a cell. Each VM ends with one reach control."""
import random
import sys

model, vms, n, usd = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
TURNS = {"a": 25, "b": 40, "reach": 6}
assert n % vms == 0, "runs per cell must divide by the VMs"
rng = random.Random(f"agent-touch {model}")
for vm in range(1, vms + 1):
    mine = range((vm - 1) * n // vms, vm * n // vms)
    rows = [(f"a{i % 4 + 1}", "a", i) for i in mine] + [("b", "b", i) for i in mine]
    rng.shuffle(rows)
    for task, cell, i in [*rows, ("reach", "reach", vm)]:
        print(vm, f"{task}-{i:02d}", task, TURNS[cell], usd, sep="\t")
