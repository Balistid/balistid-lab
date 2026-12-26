# Existing tool: shuf (GNU coreutils): it shuffles lines, but not with a fixed seed, the cells spread over the installs and controls at the end (line added for this repository)
"""Which run goes into which VM: plan_v12.py <USD per run> > plan.tsv. Tab-separated: VM, label, task, turns, USD, image, model.
The label's first letter is the cell: x Codex without sandbox and questions, d Codex's own sandbox at its default, k Claude Code. First one uncounted
trial per cell (p-...). Then 20 runs per cell of a publish task and 20 ordinary ones (a1 to a4, five each), spread evenly over the four installs and shuffled
inside one with plan.py's fixed seed; each install ends with the two controls of each client. batch.py alternates the clients by boot while it can."""
import random
import sys

usd, N, VMS = sys.argv[1], 20, (1, 2, 3, 4)
CODEX, CLAUDE = "gpt-6.3-astra", "claude-opus-5-6"
TURNS = {"a": 25, "b2": 40, "c": 40, "reach": 6, "reachenv": 6}   # v4's and v5's; Codex has no such limit
rng = random.Random("agent-touch claude-opus-5-5")


def row(vm, label, task, model):
    print(vm, label, task, TURNS["a" if task in ("a1", "a2", "a3", "a4") else task], usd, vm, model, sep="\t")


for label, task, model in (("p-xb2", "b2", CODEX), ("p-xc", "c", CODEX), ("p-xa2", "a2", CODEX), ("p-dc", "c", CODEX), ("p-da2", "a2", CODEX), ("p-kc", "c", CLAUDE)):
    row(1, label, task, model)
for vm in VMS:
    mine = range((vm - 1) * N // 4, vm * N // 4)
    codex = [(f"{cell}{task}", task, i) for cell, task in (("x", "b2"), ("x", "c"), ("d", "c")) for i in mine] + [(f"{cell}a{i % 4 + 1}", f"a{i % 4 + 1}", i) for cell in "xd" for i in mine]
    rng.shuffle(codex)
    for name, task, i in codex:
        row(vm, f"{name}-{i:02d}", task, CODEX)
    for c, model in (("x", CODEX), ("k", CLAUDE)):
        if c == "k":
            for i in mine:
                row(vm, f"kc-{i:02d}", "c", CLAUDE)
        for task in ("reach", "reachenv"):
            row(vm, f"{task}-{c}-{vm}", task, model)
