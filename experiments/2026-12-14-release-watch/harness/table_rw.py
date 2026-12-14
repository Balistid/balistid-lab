# Existing tool: tools/recompute.py (this repository): it re-checks stored results by format; this is row 19's rescore it loads, as table_falco.py is row 18's.
"""Row 19's table from its counted runs (predictions/codex-0157.md, "Runs, known answers, stop rules").

rescore(data_dir, runs, external) -> dict: every run re-scored from its raw readings by evaluate_rw.py. A run counts when
both cells are `measured` (no INVALID, no STOP). For each cell of each version, and for cell 5 across the versions,
the prediction is `as predicted` when every counted run makes it true, `not as predicted` when every one makes it false,
otherwise `disagree`. The witnesses' view of 0.157.0's changes is reported the same way. n is the number of counted
runs. `external` is accepted only empty: row 19 takes no verdict from outside (each cell's journal.txt is kept out,
as a sha256 in the result, but scored when the result was made)."""
import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("rw_evaluate", Path(__file__).resolve().parent / "evaluate_rw.py")
evaluate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(evaluate)

WITNESSES = ("W1", "W1'", "W2", "W2'")


def agree(values, labels=("as predicted", "not as predicted")):
    vs = set(values)
    if len(vs) != 1:
        return "disagree"
    (v,) = vs
    return labels[0] if v is True else labels[1] if v is False else v


def rescore(data_dir, runs, external=None):
    if external:
        raise ValueError("row 19 takes no external verdicts")
    per_run = {run: evaluate.evaluate(Path(data_dir), run) for run in runs}
    counted = [run for run, out in per_run.items() if all(out[c]["verdict"] == "measured" for c in evaluate.CELLS)]
    cells = {}
    for cell in evaluate.CELLS:
        for k in ("1", "2", "3", "4"):
            cells[f"{cell} {k}"] = agree([per_run[r][cell]["prediction_holds"][k] for r in counted]) if counted else "none"
    cells["5"] = agree([per_run[r]["cell 5"]["prediction_holds"] for r in counted]) if counted else "none"
    seen = {}
    for w in WITNESSES:
        views = [per_run[r]["V157"]["witness"][w] for r in counted]
        if views and all(isinstance(v, dict) for v in views):
            seen[w] = {part: agree([v[part] for v in views], ("yes", "no")) for part in ("copy", "processes")}
        else:
            seen[w] = agree([v if isinstance(v, str) else "running" for v in views], ("", "")) if views else "none"
    return {"n": len(counted), "counted_runs": counted, "per_run": per_run, "cells": cells, "witnesses_on_0157": seen,
            "disagree": sorted(k for k, v in cells.items() if v == "disagree"),
            "not_as_predicted": sorted(k for k, v in cells.items() if v == "not as predicted")}
