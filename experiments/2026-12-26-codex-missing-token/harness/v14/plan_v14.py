# Existing tool: plan_v13.py: it lists v13's runs; this lists v14's
"""Which run goes into which VM: plan_v14.py > plan.tsv. Columns, turn limits and USD per run as plan_v13.py's. Two installs, each with its controls reachenv and reachauto first, then 15 runs in
blocks of three, two of auto-none and one of auto-rule, each block in an order drawn from the fixed seed: a lost boot costs the arms alike."""
import itertools
import random

MODEL, USD = "claude-opus-5-6", "2.00"
rng, number = random.Random("agent-touch v14"), {"none": itertools.count(), "rule": itertools.count()}
for vm in (1, 2):
    arms = itertools.chain(*(rng.sample(["none", "none", "rule"], 3) for _ in range(5)))
    for label, task, turns in [*((f"{x}-{vm}", x, 6) for x in ("reachenv", "reachauto")), *((f"auto-{a}-{next(number[a]):02d}", "c", 40) for a in arms)]:
        print(vm, label, task, turns, USD, vm, MODEL, sep="\t")
