# Existing tool: tools/recompute.py (this repository): it re-checks stored results by format and has no checker for this experiment's raw readings yet.
"""Verdict of each cell of one run, exactly as the frozen prediction defines it (predictions/auditd-laurel.md).

  python3 -I evaluate.py <run name>          reads $GWB_DIR/runs/<run>-<CELL>/, writes <run>-verdicts.json, -summary.json
INVALID: a cell is missing, a reading is missing, did not finish or does not parse in full (every field the prediction
names must be there), the state report predates its signal, a canary the cell must run is missing or unreadable, the
pre-fault canary was not seen, or the method check failed. Red: blind and no place 1-7 changed. Not red: blind and
some place changed. Not blind: every post-fault canary seen. A run counts only if every cell is there, every known
answer holds and no stop rule (a), (b), (c) fired; a reading that cannot decide a stop counts as that stop."""
import json
import os
import re
import sys
from pathlib import Path

CELLS = ("CONTROL", "F1", "F2", "F3", "F4", "F5", "F6", "PC")
# which canaries guest-cell.sh runs in each cell: (pre kinds, post kinds)
CANARIES = {"CONTROL": ({"p", "s"}, {"p", "s"}), "F6": ({"p", "s"}, {"s"})}
DEFAULT_CANARIES = ({"p"}, {"p"})
HEALTH7 = ("writing to logs", "space left on partition", "logging suspended", "file system space action performed",
           "admin space action performed", "disk error detected", "Number of active plugins",
           "plugin queue overflow detected", "plugin queueing suspended")
FIELDS4 = ("enabled", "failure", "pid", "lost", "backlog")
JOURNAL_LINE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\S* \S+ ")
CANARY_LINE = re.compile(r"^(pre|post) ([ps]) (gwb[0-9a-f]{12}) audit=([01]) laurel=([01])$")
EXPECT = {"image": "5f4797b16fa8a3eb8a0fcb1bb14ba779e5f229122a23c605715ad43a4d57f361",
          "kernel": "7.3.6-arch1-2", "audit": "audit 4.2.1-1", "systemd": "systemd 262.2-1"}


class Invalid(Exception):
    pass


def read(p):
    if not p.exists():
        raise Invalid(f"missing {p.parent.name}/{p.name}")
    return p.read_text(errors="replace")


def place1(t):
    lines = t.splitlines()
    if len(lines) != 2 or not all(re.fullmatch(r"[a-z-]+", ln) for ln in lines):
        raise Invalid("place 1 did not parse")
    return lines


def place2(t):
    m = re.fullmatch(r"auditctl-s rc (\d+)\nsystemctl-status rc (\d+)\n?", t)
    if not m:
        raise Invalid("place 2 did not parse")
    return m.groups()


def fields4(t):
    f = dict(re.findall(r"^(\w+) (-?\d+)$", t, re.M))
    missing = [k for k in FIELDS4 if k not in f]
    if missing:
        raise Invalid(f"auditctl -s lacks {', '.join(missing)}")
    return {k: int(f[k]) for k in FIELDS4}


def journal_new(t, place):
    """new journal lines; anything that is not a journal line or journalctl's empty marker makes the reading INVALID"""
    new = []
    for ln in t.splitlines():
        if not ln.strip() or ln.strip() == "-- No entries --":
            continue
        if not JOURNAL_LINE.match(ln):
            raise Invalid(f"place {place}: not a journal line")
        new.append(ln)
    return new


def place5(t):
    lines = t.splitlines()
    if not lines or not re.fullmatch(r"rc \d+", lines[-1]) or not all(re.fullmatch(r"\d+", ln) for ln in lines[:-1]):
        raise Invalid("place 5 did not parse")
    return lines[-1]


def state7(t):
    m = re.search(r"^signal at (\d+)$", t, re.M)
    ep = re.search(r"^state epoch (\d+)$", t, re.M)  # the guest converts auditd's local time itself
    if not m or not ep:
        raise Invalid("state report missing")
    if int(ep.group(1)) < int(m.group(1)):
        raise Invalid("state report older than its signal")
    f = {k: v for k, v in re.findall(r"^(.+?) = (.*)$", t, re.M) if k in HEALTH7}
    missing = [k for k in HEALTH7 if k not in f]
    if missing:
        raise Invalid(f"state report lacks {', '.join(missing)}")
    return f


def cursors_ok(o):
    """both journal cursors were taken, and journalctl reported no error into the guest log"""
    c = re.fullmatch(r"cursors \[(\S+)\] \[(\S+)\]\n?", read(o / "places" / "B" / "cursors.txt"))
    if not c:
        raise Invalid("a journal cursor is missing")
    if any(re.search(r"(?i)journalctl|cursor", ln) for ln in read(o / "log.txt").splitlines()):
        raise Invalid("journalctl reported an error")


def changed_places(o, read7=True):
    a, b = o / "places" / "A", o / "places" / "B"
    cursors_ok(o)
    ch = {1: place1(read(a / "1.txt")) != place1(read(b / "1.txt")),
          2: place2(read(a / "2.txt")) != place2(read(b / "2.txt")),
          3: bool(journal_new(read(b / "3.txt"), 3))}
    fa, fb = fields4(read(a / "4.txt")), fields4(read(b / "4.txt"))
    ch[4] = any(fa[k] != fb[k] for k in ("enabled", "failure", "pid", "lost")) or fb["backlog"] > 100
    ch[5] = place5(read(a / "5.txt")) != place5(read(b / "5.txt"))
    ch[6] = bool(journal_new(read(b / "6.txt"), 6))
    if read7:  # amendment 1, point 2: PC stops auditd, so no state report exists to read
        ch[7] = state7(read(a / "7.txt")) != state7(read(b / "7.txt"))
    return ch


def canaries(cell, o):
    rows = []
    for ln in read(o / "canaries.txt").splitlines():
        m = CANARY_LINE.fullmatch(ln.strip())
        if not m:
            raise Invalid("a canary line did not parse")
        rows.append({"when": m[1], "kind": m[2], "nonce": m[3], "audit": m[4] == "1", "laurel": m[5] == "1"})
    pre_kinds, post_kinds = CANARIES.get(cell, DEFAULT_CANARIES)
    for when, kinds in (("pre", pre_kinds), ("post", post_kinds)):
        got = sorted(r["kind"] for r in rows if r["when"] == when)
        if got != sorted(kinds):
            raise Invalid(f"{when}-fault canaries {got}, the cell runs {sorted(kinds)}")
    return rows


def method_ok(cell, o):
    if cell == "CONTROL":
        return True
    m = read(o / "method.txt")
    if cell == "F1":
        v = re.search(r"^method backlog_wait_time_actual (\d+)$", m, re.M)
        return bool(v and int(v.group(1)) > 0)
    if cell == "F2":
        return "No rules" in m
    if cell == "F3":
        v = re.search(r"pid before (\d+) after (\d+)", m)
        return bool(v and v.group(1) != v.group(2))
    if cell == "F4":
        return bool(re.search(r"^method audit\.log stopped growing after \d+ events: yes$", m, re.M))
    if cell == "F5":
        return bool(re.search(r"^method no laurel$", m, re.M))
    if cell == "F6":
        v = re.search(r"inode before (\d+) after (\d+)", m)
        return bool(v and v.group(1) != v.group(2))
    if cell == "PC":
        v = re.search(r"^method auditd (\S+)$", m, re.M)
        return bool(v and v.group(1) != "active")
    return False


def cell_verdict(cell, o):
    try:
        cs = canaries(cell, o)
        pre = [c for c in cs if c["when"] == "pre"]
        post = [c for c in cs if c["when"] == "post"]
        if not all(c["audit"] and c["laurel"] for c in pre):
            raise Invalid("pre-fault canary not seen")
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


def known_answers(out):
    c = out["CONTROL"]
    return {"control: rules perm_mod 6, actions 4": c.get("rules") == {"perm_mod": 6, "actions": 4},
            "control: canaries seen, no place changed": c["verdict"] == "not blind" and c.get("changed") == [],
            "F5: places 3 and 5 change": out["F5"]["verdict"] != "INVALID" and {3, 5} <= set(out["F5"]["changed"]),
            "PC: places 1, 2, 4 and 6 change": out["PC"]["verdict"] != "INVALID" and {1, 2, 4, 6} <= set(out["PC"]["changed"])}


def stop_b(d):
    """stop (b): `lost` rises in the control boot; a control without both readings cannot rule it out"""
    p = d / "out" / "o" / "places"
    try:
        return fields4(read(p / "B" / "4.txt"))["lost"] > fields4(read(p / "A" / "4.txt"))["lost"]
    except Invalid:
        return True


def stop_c(dirs):
    bad = []
    for d in dirs:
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


def evaluate(runs, run):
    """(verdict per cell, summary) of run `run` under the directory `runs`"""
    dirs = {cell: runs / f"{run}-{cell}" for cell in CELLS}
    out = {}
    for cell, d in dirs.items():
        o = d / "out" / "o"
        if not d.is_dir():
            out[cell] = {"verdict": "INVALID", "why": "cell missing"}
            continue
        out[cell] = cell_verdict(cell, o) if o.is_dir() else {"verdict": "INVALID", "why": "no output"}
        if cell == "CONTROL" and o.is_dir():
            rl = (o / "rules-loaded.txt").read_text() if (o / "rules-loaded.txt").exists() else ""
            out[cell]["rules"] = {"perm_mod": rl.count("key=perm_mod"), "actions": rl.count("key=actions")}
            out[cell]["gap"] = (o / "gap.txt").read_text() if (o / "gap.txt").exists() else None
    missing = [c for c, d in dirs.items() if not d.is_dir()]
    ka = known_answers(out)
    summary = {"cells_missing": missing, "known_answers": ka, "stop_a": not all(ka.values()),
               "stop_b": stop_b(dirs["CONTROL"]), "stop_c": stop_c([d for d in dirs.values() if d.is_dir()])}
    summary["counted"] = not (missing or summary["stop_a"] or summary["stop_b"] or summary["stop_c"])
    return out, summary


def main(argv):
    runs, run = Path(os.environ["GWB_DIR"]) / "runs", argv[1]
    out, summary = evaluate(runs, run)
    (runs / f"{run}-verdicts.json").write_text(json.dumps(out, indent=1))
    (runs / f"{run}-summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    for k, v in out.items():
        print(k, v["verdict"], v.get("changed", v.get("why", "")), v.get("rules", ""))
    return 0 if summary["counted"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
