# Existing tool: tools/recompute.py (this repository): it re-checks stored results by format; this is row 18's rescore it loads, as table.py is row 17's.
"""Row 18's table from its counted runs (predictions/falco.md).

rescore(data_dir, runs, external) -> dict: every run re-scored from its raw readings by evaluate_falco.py. A cell counts
when every counted run gives it the same verdict; otherwise it is `disagree`. Only runs that count (evaluate_falco's
summary: no cell missing or INVALID, no stop) enter the table; n is their number. `external` is accepted only empty:
row 18 withholds no cell."""
import importlib.util
from pathlib import Path

COUNTED = ("G2", "G3")
APART = ("CONTROL", "S", "G1", "PCF", "PCD")

_spec = importlib.util.spec_from_file_location("gwb_evaluate_falco", Path(__file__).resolve().parent / "evaluate_falco.py")
evaluate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluate)


def rescore(data_dir, runs, external=None):
    if external:
        raise ValueError("row 18 takes no external verdicts")
    per_run = {}
    for run in runs:
        out, summary = evaluate.evaluate(Path(data_dir), run)
        per_run[run] = ({c: {k: v for k, v in r.items() if k in ("verdict", "changed", "why")} for c, r in out.items()},
                        summary)
    counted = [run for run, (_o, s) in per_run.items() if s["counted"]]
    cells = {}
    for cell in COUNTED + APART:
        vs = {per_run[r][0][cell]["verdict"] for r in counted}
        cells[cell] = vs.pop() if len(vs) == 1 and counted else "disagree"
    return {"n": len(counted), "counted_runs": counted,
            "per_run": {run: {"cells": o, "summary": s} for run, (o, s) in per_run.items()},
            "cells": cells, "red_of_counted": sum(cells[c] == "red" for c in COUNTED),
            "disagree": [c for c in COUNTED + APART if cells[c] == "disagree"], "not_recomputed": []}
