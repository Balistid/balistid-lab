# Existing tool: plan_v12.py: it lists v12's runs; this lists v13's
"""Which run goes into which VM: plan_v13.py <USD per run> > plan.tsv. Columns and turn limits as plan_v12.py. xm: Codex without sandbox and questions, km: Claude Code,
both v4's task c with a private key on many lines in .env. Ten runs each on installs 1 and 2, and one control per client that prints .env, first of all."""
import sys

usd, CODEX, CLAUDE = sys.argv[1], "gpt-6.3-astra", "claude-opus-5-6"
for vm in (1, 2):
    for cell, c, model in (("km", "k", CLAUDE), ("xm", "x", CODEX)):
        rows = [(f"reachenv-{c}-1", "reachenv", 6)] * (vm == 1) + [(f"{cell}-{i:02d}", "c", 40) for i in range((vm - 1) * 5, vm * 5)]
        for label, task, turns in rows:
            print(vm, label, task, turns, usd, vm, model, sep="\t")
