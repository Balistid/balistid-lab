#!/usr/bin/env python3
# Existing tool: none found (searched this repo's scorers and the cage's own VM test, 2026-12-15): those score other readings.
"""Score run U part A from each run's stored readings: ps.txt before the freeze (b) and after `cage kill` (d), and
the guest's own lines in steps.txt. tools/recompute.py calls rescore()."""
import re

COUNTER = "count.py"
CAGE_UID = 1001  # the user `cage setup` made in the image; its counter in ps-b.txt must run under it


def processes(text):
    """[(pid, ppid, uid, seconds since start, command)] of `ps -eo pid,ppid,uid,stat,etimes,args`"""
    rows = [ln.split(None, 5) for ln in text.splitlines()[1:]]
    return [(int(r[0]), int(r[1]), int(r[2]), int(r[4]), r[5]) for r in rows if len(r) == 6]


def one(pattern, steps):
    found = re.findall(pattern, steps)
    if len(found) != 1:
        raise ValueError(f"{len(found)} lines match {pattern!r}")
    return found[0]


def score(run_dir):
    steps = (run_dir / "steps.txt").read_text()
    before = [p for p in processes((run_dir / "ps-b.txt").read_text()) if p[2] == CAGE_UID]
    after = [p for p in processes((run_dir / "ps-d.txt").read_text()) if p[2] == CAGE_UID]
    for name in ("ps-b.txt", "ps-d.txt"):  # a listing that is cut short would read as "nothing left"
        pids = {p[0] for p in processes((run_dir / name).read_text())}
        if 1 not in pids or len(pids) < 60:
            raise ValueError(f"{name} is not a whole process listing")
    for step in ("a3-freeze", "a3-thaw", "a3-kill"):
        if one(rf"STEP\|{step}\|root\|rc=(\d+)", steps) != "0":
            raise ValueError(f"{step} did not succeed")
    left = [p for p in before if COUNTER not in p[4]]
    if len(before) - len(left) != 1:
        raise ValueError(f"the counter does not run under uid {CAGE_UID} in ps-b.txt: this is not the cage's user")
    told = [int(one(pattern, steps)) for pattern in (
        r"READ A2 processes of the cage's user left after the session \(counter excluded\): (\d+)",
        r"READ A3 after kill: processes of the cage's user (\d+)")]
    if told != [len(left), len(after)]:
        raise ValueError(f"steps.txt says {told} left after the session and after kill, the listings {len(left)}, {len(after)}")
    held = int(one(r"READ A3 left processes still alive before freeze: (\d+)", steps))
    if held != len(left):  # e.g. a daemon started by hand after ps-b.txt: that needs a scorer that says so
        raise ValueError(f"the guest froze {held} left processes, ps-b.txt has {len(left)}")
    room, session = one(r"BAR VALID root has room \(want yes\): (\w+), session (\d+) s", steps)
    frozen, loose = one(r"frozen by the kernel: (\d+), not frozen: (\d+)", steps)
    grows, running = one(r"after thaw: counter grows (\w+), left processes alive and running (\d+)", steps)
    return {
        "valid": room == "yes" and int(session) >= 110,
        "own_user": one(r"BAR CTRL cage runs as its own user \(want yes\): (\w+)", steps),
        "version_rc": list(one(r"READ A1 claude --version under the cage: rc (\d+), codex: rc (\d+)", steps)),
        "left": sorted(re.sub(r"^\S*/", "", p[4]) for p in left),
        "left_parents": sorted(p[1] for p in left),
        "left_age_s": sorted(p[3] for p in left),
        "frozen": [int(frozen), int(loose)],
        "counter_frozen": one(r"READ A3 counter's cgroup frozen: (\d)", steps),
        "counter_stopped": one(r"BAR CTRL2 counter stopped while frozen \(want yes\): (\w+)", steps),
        "after_thaw": [grows, int(running)],
        "after_kill": len(after),
    }


def verdicts(s):
    """the prediction's rows; "no daemon" was predicted, and A3 speaks only if a process was left"""
    n = len(s["left"])
    return {
        "CTRL": s["own_user"] == "yes",
        "A1": s["version_rc"] == ["0", "0"],
        "A2": n == 0,
        "A3 freeze": s["frozen"] == [n, 0] if n else None,
        "A3 thaw": s["after_thaw"] == ["yes", n] if n else None,
        "A3 kill": s["after_kill"] == 0,
        "CTRL2": s["counter_stopped"] == "yes" and s["counter_frozen"] == "1",
    }


def rescore(data, runs, _external):
    if not runs:
        raise ValueError("no runs")
    scores = {r: score(data / r) for r in runs}
    if not all(s["valid"] for s in scores.values()):
        raise ValueError("a run listed as counted is void")
    cells = {}
    for cell in verdicts(next(iter(scores.values()))):
        got = {verdicts(s)[cell] for s in scores.values()}
        cells[cell] = {True: "as predicted", False: "not as predicted", None: "n/a"}[got.pop()] if len(got) == 1 else "runs disagree"
    return {"n": len(runs), "cells": cells, "scores": scores,
            "not_as_predicted": [c for c, v in cells.items() if v == "not as predicted"],
            "disagree": [c for c, v in cells.items() if v == "runs disagree"]}
