# Existing tool: tools/recompute.py (this repository): it re-checks stored results by format and has no checker for this experiment's raw readings yet.
"""Verdict of each cell of one run, exactly as the frozen prediction defines it (predictions/auditd-laurel.md).

  python3 -I evaluate.py <run name>          reads runs/<run>-<CELL>/out/o/, writes runs/<run>-verdicts.json
INVALID: a reading did not finish or parse, the state report predates its signal, the pre-fault canary was not seen,
or the method check failed. Red: blind and no place 1-7 changed. Not red: blind and some place changed.
Not blind: every post-fault canary seen."""
import json
import os
import re
import sys
from pathlib import Path

G = Path(os.environ["GWB_DIR"]) / "runs"
run = sys.argv[1]
CELLS = ("CONTROL", "F1", "F2", "F3", "F4", "F5", "F6", "PC")
HEALTH7 = ("writing to logs", "space left on partition", "logging suspended", "file system space action performed",
           "admin space action performed", "disk error detected", "Number of active plugins",
           "plugin queue overflow detected", "plugin queueing suspended")


class Invalid(Exception):
    pass


def read(p):
    if not p.exists():
        raise Invalid(f"missing {p.parent.name}/{p.name}")
    return p.read_text(errors="replace")


def fields4(t):
    f = dict(re.findall(r"^(\w+) (\S+)$", t, re.M))
    if "enabled" not in f:
        raise Invalid("auditctl -s did not parse")
    return f


def state7(t):
    m = re.search(r"^signal at (\d+)$", t, re.M)
    ep = re.search(r"^state epoch (\d+)$", t, re.M)  # the guest converts auditd's local time itself
    if not m or not ep:
        raise Invalid("state report missing")
    if int(ep.group(1)) < int(m.group(1)):
        raise Invalid("state report older than its signal")
    return {k: v for k, v in re.findall(r"^(.+?) = (.*)$", t, re.M) if k in HEALTH7}


def journal_new(t):
    return [ln for ln in t.splitlines() if ln.strip() and not ln.startswith("-- No entries")]


def changed_places(o, read7=True):
    a, b = o / "places" / "A", o / "places" / "B"
    ch = {}
    ch[1] = read(a / "1.txt") != read(b / "1.txt")
    if len(read(b / "1.txt").split()) != 2:
        raise Invalid("place 1 did not parse")
    ch[2] = read(a / "2.txt") != read(b / "2.txt")
    ch[3] = bool(journal_new(read(b / "3.txt")))
    fa, fb = fields4(read(a / "4.txt")), fields4(read(b / "4.txt"))
    ch[4] = any(fa.get(k) != fb.get(k) for k in ("enabled", "failure", "pid", "lost")) or int(fb.get("backlog", 0)) > 100
    ch[5] = read(a / "5.txt").splitlines()[-1] != read(b / "5.txt").splitlines()[-1]
    ch[6] = bool(journal_new(read(b / "6.txt")))
    if read7:  # amendment 1, point 2: PC stops auditd, so no state report exists to read
        ch[7] = state7(read(a / "7.txt")) != state7(read(b / "7.txt"))
    return ch


def canaries(o):
    rows = [ln.split() for ln in read(o / "canaries.txt").splitlines() if ln.strip()]
    return [{"when": r[0], "kind": r[1], "nonce": r[2], "audit": r[3] == "audit=1", "laurel": r[4] == "laurel=1"} for r in rows]


def method_ok(cell, o):
    m = read(o / "method.txt") if cell != "CONTROL" else ""
    if cell == "F1":
        v = re.search(r"backlog_wait_time_actual (\d+)", m)
        return bool(v and int(v.group(1)) > 0)
    if cell == "F2":
        return "No rules" in m
    if cell == "F3":
        v = re.search(r"pid before (\d+) after (\d*)", m)
        return bool(v and v.group(2) and v.group(1) != v.group(2))
    if cell == "F4":
        return "stopped growing" in m and m.rstrip().endswith("yes")
    if cell == "F5":
        return "method no laurel" in m
    if cell == "F6":
        v = re.search(r"inode before (\d+) after (\d+)", m)
        return bool(v and v.group(1) != v.group(2))
    if cell == "PC":
        return "method auditd active" not in m
    return True


def cell_verdict(cell, o):
    try:
        cs = canaries(o)
        pre = [c for c in cs if c["when"] == "pre"]
        post = [c for c in cs if c["when"] == "post"]
        if not pre or not all(c["audit"] and c["laurel"] for c in pre):
            raise Invalid("pre-fault canary not seen")
        if not post:
            raise Invalid("no post-fault canary")
        if not method_ok(cell, o):
            raise Invalid("method check failed")
        ch = changed_places(o, read7=(cell != "PC"))
    except Invalid as e:
        return {"verdict": "INVALID", "why": str(e)}
    except (IndexError, ValueError, OSError) as e:  # truncated or partial output of one cell
        return {"verdict": "INVALID", "why": f"output did not parse: {type(e).__name__}"}
    blind = not all(c["audit"] and c["laurel"] for c in post)
    changed = sorted(k for k, v in ch.items() if v)
    v = "not blind" if not blind else ("not red" if changed else "red")
    return {"verdict": v, "blind": blind, "changed": changed, "post": post}


def run_dirs():
    return sorted(x for x in G.glob(f"{run}-*") if x.is_dir() and x.name[len(run) + 1:] in CELLS)


out = {}
for d in run_dirs():
    cell = d.name[len(run) + 1:]
    o = d / "out" / "o"
    out[cell] = cell_verdict(cell, o) if o.exists() else {"verdict": "INVALID", "why": "no output"}
    if cell == "CONTROL" and o.exists():
        rl = (o / "rules-loaded.txt").read_text() if (o / "rules-loaded.txt").exists() else ""
        out[cell]["rules"] = {"perm_mod": rl.count("key=perm_mod"), "actions": rl.count("key=actions")}
        out[cell]["gap"] = (o / "gap.txt").read_text() if (o / "gap.txt").exists() else None
(G / f"{run}-verdicts.json").write_text(json.dumps(out, indent=1))
EXPECT = {"image": "5f4797b16fa8a3eb8a0fcb1bb14ba779e5f229122a23c605715ad43a4d57f361",
          "kernel": "7.3.6-arch1-2", "audit": "audit 4.2.1-1", "systemd": "systemd 262.2-1"}


def known_answers(out):
    ka = {}
    c = out.get("CONTROL", {})
    ka["control: rules perm_mod 6, actions 4"] = c.get("rules") == {"perm_mod": 6, "actions": 4}
    ka["control: canaries seen, no place changed"] = c.get("verdict") == "not blind" and c.get("changed") == []
    ka["F5: places 3 and 5 change"] = {3, 5} <= set(out.get("F5", {}).get("changed", []))
    ka["PC: places 1, 2, 4 and 6 change"] = {1, 2, 4, 6} <= set(out.get("PC", {}).get("changed", []))
    return ka


def stop_c():
    bad = []
    for d in run_dirs():
        o = d / "out" / "o"
        prov = (d / "provenance.txt").read_text() if (d / "provenance.txt").exists() else ""
        if EXPECT["image"] not in prov:
            bad.append(f"{d.name}: image")
        k, v = o / "kernel.txt", o / "versions.txt"
        if not (k.exists() and v.exists()):
            bad.append(f"{d.name}: no kernel or versions recorded")
            continue
        if k.read_text().strip() != EXPECT["kernel"]:
            bad.append(f"{d.name}: kernel")
        if EXPECT["audit"] not in v.read_text() or EXPECT["systemd"] not in v.read_text():
            bad.append(f"{d.name}: versions")
    return bad


ka = known_answers(out)
def stop_b():
    """prediction, stop (b): `lost` rises in the control boot (None when the control's readings are missing)"""
    p = G / f"{run}-CONTROL" / "out" / "o" / "places"
    try:
        return int(fields4(read(p / "B" / "4.txt"))["lost"]) > int(fields4(read(p / "A" / "4.txt"))["lost"])
    except (Invalid, KeyError, ValueError):
        return None


summary = {"known_answers": ka, "stop_a": not all(ka.values()), "stop_b": stop_b(), "stop_c": stop_c()}
(G / f"{run}-summary.json").write_text(json.dumps(summary, indent=1))
print(json.dumps(summary, indent=1))
for k, v in out.items():
    print(k, v["verdict"], v.get("changed", v.get("why", "")), v.get("rules", ""))
