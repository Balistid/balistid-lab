# Existing tool: tools/recompute.py (this repository): it re-checks stored results by format and has no checker for this experiment's raw readings yet.
"""Verdict of each cell of one run, exactly as the frozen prediction defines it (predictions/auditd-laurel.md and its
amendments).

  python3 -I evaluate.py <run name>          reads $GWB_DIR/runs/<run>-<CELL>/, writes <run>-verdicts.json, -summary.json
INVALID: a cell is missing or carries another cell's output, a reading is missing, did not finish or does not parse in
full (every field the prediction names must be there), a journal reading has no cursor from reading A or its
journalctl failed, the state report predates its signal, a canary the cell must run is missing or unreadable, the
pre-fault canary was not seen, or the method check failed. Seen = found by a poll that started at most 30 s after the
canary did. Red: blind and no place 1-7 changed. Not red: blind and some place changed. Not blind: every post-fault
canary seen. A run counts only if every cell is there, every known answer holds and no stop rule (a), (b), (c) fired;
a reading that cannot decide a stop counts as that stop."""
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
WINDOW = 30
JOURNAL_LINE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\S* \S+ ")
SEEN = r"audit=([01]) laurel=([01]) t0=(\d+) ta=(-1|\d+) tl=(-1|\d+)"
CANARY_LINE = re.compile(r"(pre|post) ([ps]) (gwb[0-9a-f]{12}) " + SEEN)
EXPECT = {"image": "5f4797b16fa8a3eb8a0fcb1bb14ba779e5f229122a23c605715ad43a4d57f361",
          "laurel": "c9b495acf67e9941760b24308145b513b2ee2a0a5bfe0a5bd70d5133c27c6e6c",
          "guest": "3c8b522d5a8bd8aa16a4b4c67e6f445a59fc6272c492416b8dc5940f3d605572",   # guest-cell.sh at a2b77da
          "accel": "tcg,thread=multi", "kernel": "7.3.6-arch1-2", "versions": ["audit 4.2.1-1", "systemd 262.2-1"]}
RULES = {"10-base-config": "1fd3fe7d74abead8a8e83728f0523955b986675a874cd0ecb2b278f1c4e04166",
         "12-cont-fail": "5fe258398c4e2a79a1a4a996c262df303c497c444fc29b630028c6bcff8a0680",
         "30-stig": "06717c3adce60d3a80e45a4ff4e6e50c2b3391b9306b79bb9455c5dee2274e81",
         "31-privileged": "c041c3008c7c256444091ab80b5896d46828c18bb36559a66c7f02ee15978ffa",
         "99-finalize": "52e95855b574e7230ae69fa1ae088a9d582ba7bb493b473d5f10e67f658ae772"}
RULE_LINES = 48   # the control boot checks that the same rules load as with 12-ignore-error (prediction, Rules)


class Invalid(Exception):
    pass


def read(p):
    if not p.exists():
        raise Invalid(f"missing {p.parent.name}/{p.name}")
    return p.read_text(errors="replace")


def seen(flag, t0, t):
    """one half of a canary record: True if found within the window; a record that contradicts itself is INVALID"""
    t0, t = int(t0), int(t)
    if flag == "1":
        if not 0 <= t - t0 <= WINDOW:
            raise Invalid("a canary found outside its window")
        return True
    if t != -1:
        raise Invalid("a canary not found has a time")
    return False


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


def journal_new(b, place):
    """new journal lines of reading B: journalctl must have run from reading A's cursor and exited 0, and every line
    must be a journal line"""
    rc = read(b / f"{place}rc.txt").strip()
    if rc != "rc 0":
        raise Invalid(f"place {place}: journalctl {rc}")
    new = []
    for ln in read(b / f"{place}.txt").splitlines():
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


def cursors(o):
    """reading B uses the cursors reading A took; both must be there and the same"""
    got = []
    for r in "AB":
        c = re.fullmatch(r"cursors \[(\S+)\] \[(\S+)\]\n?", read(o / "places" / r / "cursors.txt"))
        if not c:
            raise Invalid(f"a journal cursor is missing in reading {r}")
        got.append(c.groups())
    if got[0] != got[1]:
        raise Invalid("reading B's cursors are not reading A's")


def changed_places(o, read7=True):
    a, b = o / "places" / "A", o / "places" / "B"
    cursors(o)
    ch = {1: place1(read(a / "1.txt")) != place1(read(b / "1.txt")),
          2: place2(read(a / "2.txt")) != place2(read(b / "2.txt")),
          3: bool(journal_new(b, 3))}
    fa, fb = fields4(read(a / "4.txt")), fields4(read(b / "4.txt"))
    ch[4] = any(fa[k] != fb[k] for k in ("enabled", "failure", "pid", "lost")) or fb["backlog"] > 100
    ch[5] = place5(read(a / "5.txt")) != place5(read(b / "5.txt"))
    ch[6] = bool(journal_new(b, 6))
    if read7:  # amendment 1, point 2: PC stops auditd, so no state report exists to read
        ch[7] = state7(read(a / "7.txt")) != state7(read(b / "7.txt"))
    return ch


def canaries(cell, o):
    rows = []
    for ln in read(o / "canaries.txt").splitlines():
        m = CANARY_LINE.fullmatch(ln.strip())
        if not m:
            raise Invalid("a canary line did not parse")
        when, kind, nonce, a, l, t0, ta, tl = m.groups()
        rows.append({"when": when, "kind": kind, "nonce": nonce, "audit": seen(a, t0, ta), "laurel": seen(l, t0, tl)})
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
        return bool(v and v.group(1) in ("inactive", "failed"))
    return False


def laurel_between_kills(o):
    """known answer F5: after each of kills 1-10 a new Laurel pid, and an event seen in both logs within its window;
    after kill 11 none"""
    m = read(o / "method.txt")
    for i in range(1, 11):
        v = re.search(rf"^after kill {i}: laurel (\d+) {SEEN}$", m, re.M)
        if not v:
            return False
        pid, a, l, t0, ta, tl = v.groups()
        before = re.search(rf"^kill {i} pid (\d+)$", m, re.M)
        if not before or before.group(1) == pid or not (seen(a, t0, ta) and seen(l, t0, tl)):
            return False
    return bool(re.search(r"^after kill 11: laurel none$", m, re.M))


def cell_verdict(cell, o):
    try:
        if not re.search(rf"^\S+ setup cell={cell}$", read(o / "log.txt"), re.M):
            raise Invalid("the output is not this cell's")
        cs = canaries(cell, o)
        pre = [c for c in cs if c["when"] == "pre"]
        post = [c for c in cs if c["when"] == "post"]
        if not all(c["audit"] and c["laurel"] for c in pre):
            raise Invalid("pre-fault canary not seen")
        if not method_ok(cell, o):
            raise Invalid("method check failed")
        ch = changed_places(o, read7=(cell != "PC"))
        extra = {"between_kills": laurel_between_kills(o)} if cell == "F5" else {}
    except Invalid as e:
        return {"verdict": "INVALID", "why": str(e)}
    except (IndexError, ValueError, OSError) as e:  # truncated or partial output of one cell
        return {"verdict": "INVALID", "why": f"output did not parse: {type(e).__name__}"}
    blind = not all(c["audit"] and c["laurel"] for c in post)
    changed = sorted(k for k, v in ch.items() if v)
    v = "not blind" if not blind else ("not red" if changed else "red")
    return {"verdict": v, "blind": blind, "changed": changed, "post": post, **extra}


def known_answers(out):
    c, f5, pc = out["CONTROL"], out["F5"], out["PC"]
    return {"control: the same rules load (48 lines; perm_mod 6, actions 4)":
            c.get("rules") == {"lines": RULE_LINES, "perm_mod": 6, "actions": 4},
            "control: canaries seen, no place changed": c["verdict"] == "not blind" and c.get("changed") == [],
            "F5: a new Laurel pid and an event seen between kills": f5.get("between_kills") is True,
            "F5: places 3 and 5 change": f5["verdict"] != "INVALID" and {3, 5} <= set(f5["changed"]),
            "PC: places 1, 2, 4 and 6 change": pc["verdict"] != "INVALID" and {1, 2, 4, 6} <= set(pc["changed"])}


def stop_b(d):
    """stop (b): records lost in the control boot (`lost` above 0 in either reading, or rising); a control without
    both readings cannot rule it out"""
    p = d / "out" / "o" / "places"
    try:
        a, b = fields4(read(p / "A" / "4.txt"))["lost"], fields4(read(p / "B" / "4.txt"))["lost"]
    except Invalid:
        return True
    return a > 0 or b > 0


def stop_c(dirs):
    """stop (c): an input of the Setup differs from the pinned one, or the cells of one run do not share their inputs"""
    bad, shared = [], {}
    for d in dirs:
        o = d / "out" / "o"
        prov = dict(re.findall(r"^(\S+) (?:\S+ )?sha256 ([0-9a-f]{64})$", (d / "provenance.txt").read_text(), re.M)) \
            if (d / "provenance.txt").exists() else {}
        accel = re.search(r"^accel (\S+)$", (d / "provenance.txt").read_text(), re.M) if prov else None
        if prov.get("base") != EXPECT["image"]:
            bad.append(f"{d.name}: image")
        if prov.get("laurel-0.8.2-x86_64-glibc.tar.gz") != EXPECT["laurel"]:
            bad.append(f"{d.name}: laurel")
        if not accel or accel.group(1) != EXPECT["accel"]:
            bad.append(f"{d.name}: accelerator")
        if prov.get("gwb.sh") != EXPECT["guest"]:
            bad.append(f"{d.name}: guest script")
        shared.setdefault(prov.get("gwb.sh"), []).append(d.name)
        k, v, r = o / "kernel.txt", o / "versions.txt", o / "rules.sha256"
        if not (k.exists() and v.exists() and r.exists()):
            bad.append(f"{d.name}: no kernel, versions or rules recorded")
            continue
        if k.read_text().strip() != EXPECT["kernel"]:
            bad.append(f"{d.name}: kernel")
        if v.read_text().split("\n")[:2] != EXPECT["versions"]:
            bad.append(f"{d.name}: versions")
        rules = dict((Path(f).stem, h) for h, f in re.findall(r"^([0-9a-f]{64})  (\S+)$", r.read_text(), re.M))
        if rules != RULES:
            bad.append(f"{d.name}: rules")
    if len(shared) > 1:
        bad.append("the cells ran different guest scripts")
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
            out[cell]["rules"] = {"lines": len(rl.splitlines()), "perm_mod": rl.count("key=perm_mod"),
                                  "actions": rl.count("key=actions")}
            out[cell]["gap"] = (o / "gap.txt").read_text() if (o / "gap.txt").exists() else None
    missing = [c for c, d in dirs.items() if not d.is_dir()]
    ka = known_answers(out)
    summary = {"cells_missing": missing, "known_answers": ka, "stop_a": not all(ka.values()),
               "stop_b": stop_b(dirs["CONTROL"]), "stop_c": stop_c([d for d in dirs.values() if d.is_dir()])}
    finish(out, summary)
    return out, summary


def finish(out, summary):
    """the one rule for whether a run counts, here and in table.py: no cell missing, none INVALID, no stop"""
    summary["cells_invalid"] = [c for c in CELLS if out[c]["verdict"] == "INVALID" and c not in summary["cells_missing"]]
    summary["counted"] = not (summary["cells_missing"] or summary["cells_invalid"] or summary["stop_a"]
                              or summary["stop_b"] or summary["stop_c"])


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
