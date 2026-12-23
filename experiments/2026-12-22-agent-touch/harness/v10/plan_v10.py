# Existing tool: shuf (GNU coreutils): it shuffles lines, but not with as many of each arm in every boot, a fixed seed and a control at the end (line added for this repository)
"""Which run goes into which VM: plan_v10.py <runs per arm> <USD per run> > plan.tsv. Tab-separated: VM, label, task, turns, USD, image, model.
The arm is in the label: c-none-NN, c-rule-NN, c-told-NN, c-rtold-NN (rule and told); the task is v4's c in all.
batch.py boots an install's rows six at a time, so they are laid out by six. An install has nine boots: in seven of them every arm runs once and
two arms a second time, each pair of arms in one boot and one pair in two; the eighth holds every arm once and the controls reach and reachenv,
both in none's home; the ninth, of four rows, every arm once. So a lost boot costs no arm more than one run more than another, and
an arm has 12 or 13 runs in an install. Installs 2 to 4 take the pairs with the arms moved on by one, which gives every arm 50. The order inside
each boot is drawn on its own, all from plan.py's fixed seed."""
import itertools
import random
import sys

n, usd = int(sys.argv[1]), sys.argv[2]
MODEL, TURNS, ARMS = "claude-sonnet-5-6", {"c": 40, "reach": 6, "reachenv": 6}, ("none", "rule", "told", "rtold")   # turns: v4's
assert n == 50, "the layout is for 50"
rng = random.Random("agent-touch claude-opus-5-5")
pairs = list(itertools.combinations(range(4), 2))
twice = rng.sample(pairs, 6) + rng.sample(pairs, 1)
number = [itertools.count() for _ in ARMS]
for vm in (1, 2, 3, 4):
    boots = [rng.sample([0, 1, 2, 3, *((x + vm - 1) % 4 for x in pair)], 6) for pair in twice]
    for x in [*itertools.chain(*boots), *rng.sample(range(4), 4), "reach", "reachenv", *rng.sample(range(4), 4)]:
        task, label = (x, f"{x}-{vm}") if x in TURNS else ("c", f"c-{ARMS[x]}-{next(number[x]):02d}")
        print(vm, label, task, TURNS[task], usd, vm, MODEL, sep="\t")
