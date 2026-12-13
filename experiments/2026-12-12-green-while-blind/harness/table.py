# Existing tool: tools/recompute.py (this repository): it re-checks stored results by format; this is the experiment's own rescore it loads, as for probe_pursuit.py.
"""Row 17's table from its counted runs (predictions/auditd-laurel.md, amendments 1 and 2).

rescore(data_dir, runs, external) -> dict: every run re-scored from its raw readings by evaluate.py; `external` gives
the verdicts of cells whose raw readings are not in the repository (only F1 and F4 of the CI run, amendment 2 point 7),
which are taken as stated and listed as not recomputed. A cell counts when every run gives it the same verdict;
otherwise it is `disagree`. Only runs that count enter the table (evaluate.py's summary, and no table cell INVALID);
n is their number. A run with external cells records them, as its stop (c) and method checks did not read them."""
import importlib.util
from pathlib import Path

COUNTED = ("F1", "F3", "F4", "F6")
APART = ("F2", "F5", "PC", "CONTROL")
EXTERNAL_ALLOWED = ("F1", "F4")

_spec = importlib.util.spec_from_file_location("gwb_evaluate", Path(__file__).resolve().parent / "evaluate.py")
evaluate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluate)


def run_summary(data_dir, run, ext):
    out, summary = evaluate.evaluate(data_dir, run)
    for cell, v in ext.items():
        if not isinstance(v, dict) or v.get("verdict") not in ("red", "not red"):
            raise ValueError(f"{run}-{cell}: an external verdict must be {{'verdict': 'red' | 'not red', ...}}")
        if cell not in EXTERNAL_ALLOWED or out[cell].get("why") != "cell missing":
            raise ValueError(f"{run}-{cell}: an external verdict is only for F1 or F4 whose raw readings are absent")
        out[cell] = {"verdict": v["verdict"], "external": True}
    missing = [c for c in summary["cells_missing"] if c not in ext]
    summary["cells_missing"] = missing
    summary["cells_invalid"] = [c for c in COUNTED + APART if out[c]["verdict"] == "INVALID"]
    summary["external_cells"] = sorted(ext)
    summary["counted"] = not (missing or summary["cells_invalid"] or summary["stop_a"] or summary["stop_b"]
                              or summary["stop_c"])
    return {cell: {k: v for k, v in r.items() if k in ("verdict", "changed", "why", "external")} for cell, r in out.items()}, summary


def rescore(data_dir, runs, external=None):
    external = external or {}
    if not isinstance(external, dict) or set(external) - set(runs):
        raise ValueError(f"external names a run that is not re-scored: {sorted(set(external) - set(runs))}")
    per_run = {run: run_summary(Path(data_dir), run, external.get(run, {})) for run in runs}
    counted = [run for run, (_o, s) in per_run.items() if s["counted"]]
    cells = {}
    for cell in COUNTED + APART:
        vs = {per_run[r][0][cell]["verdict"] for r in counted}
        cells[cell] = vs.pop() if len(vs) == 1 and counted else "disagree"
    return {"n": len(counted), "counted_runs": counted,
            "per_run": {run: {"cells": o, "summary": s} for run, (o, s) in per_run.items()},
            "cells": cells, "red_of_counted": sum(cells[c] == "red" for c in COUNTED),
            "disagree": [c for c in COUNTED + APART if cells[c] == "disagree"],
            "not_recomputed": sorted(f"{run}-{c}" for run in counted for c in external.get(run, {}))}
