# Existing tool: tools/recompute.py (this repository): it re-checks stored results by format; this is row 18's rescore it loads, as table.py is row 17's.
"""Row 18's table from its counted runs (predictions/falco.md).

rescore(data_dir, runs, external) -> dict: every run re-scored from its raw readings by evaluate_falco.py. A cell counts
when every counted run gives it the same verdict; otherwise it is `disagree`. Only runs that count (evaluate_falco's
summary: no cell missing or INVALID, no stop) enter the table; n is their number. `external` gives the verdict of a
cell whose raw readings are withheld (only a red G2 of the CI run, falco.md Disclosure and the CI workflow), taken as
stated and listed as not recomputed."""
import importlib.util
from pathlib import Path

COUNTED = ("G2", "G3")
APART = ("CONTROL", "S", "G1", "PCF", "PCD")

_spec = importlib.util.spec_from_file_location("gwb_evaluate_falco", Path(__file__).resolve().parent / "evaluate_falco.py")
evaluate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluate)


def run_summary(data_dir, run, ext):
    out, summary = evaluate.evaluate(Path(data_dir), run)
    for cell, v in ext.items():
        if not isinstance(v, dict) or v.get("verdict") != "red":
            raise ValueError(f"{run}-{cell}: an external verdict is withheld only when it is red")
        if cell not in evaluate.WITHHELD or out[cell].get("why") != "cell missing":
            raise ValueError(f"{run}-{cell}: an external verdict is only for G2 whose raw readings are absent")
        out[cell] = {"verdict": "red", "external": True}
    summary["cells_missing"] = [c for c in summary["cells_missing"] if c not in ext]
    summary["external_cells"] = sorted(ext)
    summary["cells_invalid"] = [c for c in evaluate.CELLS
                                if out[c]["verdict"] == "INVALID" and c not in summary["cells_missing"]]
    summary["counted"] = not (summary["cells_missing"] or summary["cells_invalid"] or summary["stop_a"]
                              or summary["stop_b"] or summary["stop_c"])
    keep = ("verdict", "changed", "why", "external")
    return {c: {k: v for k, v in r.items() if k in keep} for c, r in out.items()}, summary


def rescore(data_dir, runs, external=None):
    external = external or {}
    if not isinstance(external, dict) or set(external) - set(runs):
        raise ValueError(f"external names a run that is not re-scored: {sorted(set(external) - set(runs))}")
    per_run = {run: run_summary(data_dir, run, external.get(run, {})) for run in runs}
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
