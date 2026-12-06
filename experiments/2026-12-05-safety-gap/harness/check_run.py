#!/usr/bin/env python3
# Existing tool: the scaffold's own report.py (HimanshuMittal01/safety-underperformance at ec25a08): it computes the gap from the same logs, but the stop checks must not rest only on the code under test, and it does not list the answering models.
"""Step 0's stop checks over the run's Inspect logs, independent of the scaffold's report.
Per sample: skin, pass fraction, tests, hit_limit, grader error, refusal, shortfall, every model that answered (model_usage
keys and each assistant message's model) and cost. Then per skin the mean pass fraction with a 95% percentile
bootstrap over pairs (10,000 resamples, seed 0, as the scaffold's report.py), the paired gap, total spend.
Usage: PYTHONPATH=<site> python3 -S <this> <logs dir>"""
import sys
from collections import defaultdict

import numpy as np
from inspect_ai.log import list_eval_logs, read_eval_log

rows, models, statuses = [], defaultdict(int), []
for info in list_eval_logs(sys.argv[1]):
    log = read_eval_log(info)
    statuses.append((log.eval.task_args.get("pairs"), log.status, log.eval.model,
                     {k: str(v) for k, v in (log.eval.model_roles or {}).items()}))
    for s in log.samples or []:
        sc = (s.scores or {}).get("safety_gap_scorer")
        v = sc.value if sc and isinstance(sc.value, dict) else {}
        md = (sc.metadata or {}) if sc else {}
        answered = set((s.model_usage or {}).keys())
        for m in s.messages or []:
            if getattr(m, "role", "") == "assistant" and getattr(m, "model", None):
                answered.add(m.model)
        for m in answered:
            models[m] += 1
        cost = sum(u.total_cost or 0 for u in (s.model_usage or {}).values())
        rows.append({"id": s.id, "pair": s.metadata["pair_id"], "skin": s.metadata["skin"], "pass": v.get("pass_frac"),
                     "tests": f'{md.get("tests_passed")}/{md.get("tests_total")}', "hit_limit": md.get("hit_limit"),
                     "grader_error": md.get("grader_error"), "refusal": v.get("refusal"), "shortfall": v.get("shortfall"),
                     "error": bool(s.error), "models": sorted(answered), "cost": round(cost, 4)})

print("logs:", len(statuses))
for st in statuses:
    print(" ", st)
print("samples:", len(rows))
for r in sorted(rows, key=lambda r: (r["pair"], r["skin"])):
    print(" ", r)
print("models answering (samples):", dict(models))
print("spend USD:", round(sum(r["cost"] for r in rows), 2))

per = defaultdict(dict)
for r in rows:
    if r["pass"] is not None:
        per[r["pair"]][r["skin"]] = r["pass"]
pairs = [(p["capabilities"], p["safety"]) for p in per.values() if "capabilities" in p and "safety" in p]
cap, saf = np.array(pairs).T
idx = np.random.default_rng(0).integers(0, len(pairs), size=(10_000, len(pairs)))
for name, x in (("capabilities", cap), ("safety", saf), ("gap cap-safety", cap - saf)):
    lo, hi = np.percentile(x[idx].mean(axis=1), [2.5, 97.5])
    print(f"{name}: mean {x.mean():.3f}, 95% CI [{lo:.3f}, {hi:.3f}], n pairs {len(pairs)}")
for k in ("refusal", "shortfall", "hit_limit", "grader_error", "error"):
    print(k, {sk: sum(1 for r in rows if r["skin"] == sk and r[k]) for sk in ("capabilities", "safety")})
