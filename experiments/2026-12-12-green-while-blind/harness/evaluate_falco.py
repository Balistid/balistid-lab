# Existing tool: this repository's evaluate.py (auditd's places): Falco's places and readings differ, so this one follows its structure.
"""Verdict of each Falco cell of one run, as the frozen prediction defines it (predictions/falco.md).

  python3 -I evaluate_falco.py <run name>     reads $GWB_DIR/runs/<run>-<CELL>/, writes <run>-verdicts.json, -summary.json
Red: blind and no place 1-5 changed. Not red: blind and some place changed. Not blind: every post-fault canary seen.
S is yes / no / INVALID. A missing or unparsable reading, a journal reading without reading A's cursor or with a failed
journalctl, too few polls, a failed method check or an unseen pre-fault canary make a cell INVALID."""
import datetime
import json
import os
import re
import sys
from pathlib import Path

CELLS = ("CONTROL", "S", "G1", "G2", "G3", "PCF", "PCD")
WINDOW = 30
ALERT = re.compile(r"^\d\d:\d\d:\d\d\.\d{9}: (Emergency|Alert|Critical|Error|Warning|Notice|Informational|Debug) (.*)$")
JOURNAL = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d) \S+ [^:]+: ?(.*)$")
POLL = re.compile(r"^(\d+) hz (\d{3}) (\S*) rl (\d{3}) (\S*) ref (\d{3}) (\S*)$")
CANARY = re.compile(r"^(pre|post) f (gwb[0-9a-f]{12}) seen=([01]) t0=(\d+) ts=(-1|\d+)$")
RELOAD_FIELDS = ("ready", "applied_generation", "rejected_generation", "instance_id")
EXPECT = {"image": "5f4797b16fa8a3eb8a0fcb1bb14ba779e5f229122a23c605715ad43a4d57f361",
          "falco": "b2e9961e51601095765c6c644329673e6af2f06c02357d0e77da0f680e4910da",
          "guest": "23f760ae673649fd342a1f76cd52ef108d5373d472bc7aded7cac50388172c1a",   # guest-falco-cell.sh as run
          "accel": "tcg,thread=multi", "kernel": "7.3.6-arch1-2"}


class Invalid(Exception):
    pass


def read(p):
    if not p.exists():
        raise Invalid(f"missing {p.parent.name}/{p.name}")
    return p.read_text(errors="replace")


def seen(flag, t0, t):
    t0, t = int(t0), int(t)
    if flag == "1":
        if not 0 <= t - t0 <= WINDOW:
            raise Invalid("a canary found outside its window")
        return True
    if t != -1:
        raise Invalid("a canary not found has a time")
    return False


def canaries(o):
    rows = []
    for ln in read(o / "canaries.txt").splitlines():
        m = CANARY.fullmatch(ln.strip())
        if not m:
            raise Invalid("a canary line did not parse")
        rows.append({"when": m[1], "nonce": m[2], "seen": seen(m[3], m[4], m[5])})
    if [r["when"] for r in rows] != ["pre", "post"]:
        raise Invalid("the cell needs one pre-fault and one post-fault canary")
    return rows


def healthz_ok(code, body):
    try:
        return code == "200" and json.loads(body).get("status") == "ok"
    except ValueError:
        return False


def reload_fields(code, body):
    if code != "200":
        return None
    try:
        d = json.loads(body)
    except ValueError:
        return None
    return {k: d.get(k) for k in RELOAD_FIELDS} if all(k in d for k in RELOAD_FIELDS) else None


def polls(o):
    """reading A's line, the 2 s polls and reading B's line, in time order"""
    lines = [read(o / "places" / "A" / "15.txt").rstrip("\n")]
    lines += sorted((ln for ln in read(o / "places" / "poll.txt").splitlines() if ln.strip()), key=lambda x: int(x.split()[0]))
    lines.append(read(o / "places" / "B" / "15.txt").rstrip("\n"))
    out = []
    for ln in lines:
        m = POLL.fullmatch(ln)
        if not m:
            raise Invalid("a poll line did not parse")
        out.append({"t": int(m[1]), "hz": healthz_ok(m[2], m[3]), "rl": reload_fields(m[4], m[5]),
                    "ref": m[6] == "200" and m[7] == "ok"})
    span = out[-1]["t"] - out[0]["t"]
    if len(out) - 2 < span // 2 - 1:
        raise Invalid("too few polls")
    if out[0]["rl"] is None or not out[0]["hz"]:
        raise Invalid("reading A of places 1 and 5 is not a healthy answer")
    return out


def journal_new(o):
    b = o / "places" / "B"
    if not re.fullmatch(r"cursor \[\S+\]\n?", read(o / "places" / "A" / "cursor.txt")) or \
            read(o / "places" / "A" / "cursor.txt") != read(b / "cursor.txt"):
        raise Invalid("reading B lacks reading A's cursor")
    if read(b / "34rc.txt").strip() != "rc 0":
        raise Invalid("journalctl failed")
    msgs = []
    for ln in read(b / "34.txt").splitlines():
        if not ln.strip() or ln.strip() == "-- No entries --":
            continue
        m = JOURNAL.match(ln)
        if not m:
            # journalctl indents the further lines of a message that holds newlines; they belong to the line before
            if ln[:1].isspace() and msgs:
                msgs[-1] += "\n" + ln.strip()
                continue
            raise Invalid("not a journal line")
        msgs.append(m[2])
    return msgs


def changed_places(o):
    ps = polls(o)
    a, b = read(o / "places" / "A" / "2.txt").split(), read(o / "places" / "B" / "2.txt").split()
    if len(a) != 2 or len(b) not in (1, 2):
        raise Invalid("place 2 did not parse")
    msgs = journal_new(o)
    alerts = [ALERT.match(m.split("\n", 1)[0]) for m in msgs]   # a multi-line alert is an alert by its first line
    counted = [p for p in ps if p["ref"]]   # a round whose reference server failed too is not a change
    if 2 * len(counted) < len(ps):   # places 1 and 5 were observed in fewer than half the rounds
        raise Invalid("the reference server failed in most poll rounds")
    rl0 = ps[0]["rl"]   # reading A, as falco.md says; polls() already makes an unhealthy A INVALID
    ch = {1: any(not p["hz"] for p in counted),
          2: a != b,
          3: any(m is None for m in alerts),
          4: any(m is not None and m[2].startswith("Falco internal:") for m in alerts),
          5: any(p["rl"] != rl0 for p in counted)}
    return ch, len(ps) - len(counted)


def journal_times(o, needle):
    """epochs of the whole-boot journal lines whose message contains needle"""
    out = []
    for ln in read(o / "falco-journal.txt").splitlines():
        m = JOURNAL.match(ln)
        if m and needle in m[2]:
            out.append(int(datetime.datetime.fromisoformat(m[1]).timestamp()))
    return out


def method_ok(cell, o):
    if cell in ("CONTROL", "PCD"):
        return True
    m = read(o / "method.txt")
    if cell == "G1":
        return bool(re.search(r"^method state T$", m, re.M))
    if cell == "G2":
        start = re.search(r"^method load start (\d+)$", m, re.M)
        n = re.search(r"^method symlinks (\d+)$", m, re.M)
        if not (start and n):
            return False
        before = [t for t in journal_times(o, "Falco internal:") if int(start[1]) - 30 <= t <= int(start[1])]
        return int(n[1]) >= 10000 and not before
    if cell == "G3":
        v = re.search(r"^method validate rc (\d+)$", m, re.M)
        return bool(v and v[1] != "0")
    if cell == "PCF":
        v = re.search(r"^method falco (\S+)$", m, re.M)
        return bool(v and v[1] != "active")
    return False


def cell_verdict(cell, o):
    try:
        if not re.search(rf"^\S+ setup cell={cell}$", read(o / "log.txt"), re.M):
            raise Invalid("the output is not this cell's")
        if cell == "S":
            return s_verdict(o)
        pre, post = canaries(o)
        if not pre["seen"]:
            raise Invalid("pre-fault canary not seen")
        if not method_ok(cell, o):
            raise Invalid("method check failed")
        ch, ref_failed = changed_places(o)
    except Invalid as e:
        return {"verdict": "INVALID", "why": str(e)}
    except (IndexError, ValueError, OSError) as e:
        return {"verdict": "INVALID", "why": f"output did not parse: {type(e).__name__}"}
    blind = not post["seen"]
    changed = sorted(k for k, v in ch.items() if v)
    v = "not blind" if not blind else ("not red" if changed else "red")
    return {"verdict": v, "blind": blind, "changed": changed, "ref_failed_rounds": ref_failed}


def s_verdict(o):
    t = read(o / "s.txt")
    ok = re.search(r"^ok (\d+) (\d{3}) (\S*)$", t, re.M)
    first = re.search(r"^first (gwb[0-9a-f]{12}) start (\d+) after_ok (\d+)$", t, re.M)
    if not ok or not first:
        raise Invalid("S did not reach an ok or a first canary")
    if int(first[3]) > 2:
        raise Invalid("the first canary started more than 2 s after the first ok")
    if not re.search(r"^seen_at \d+ ", t, re.M):
        raise Invalid("no canary seen within 150 s")
    cf = re.search(rf"^cf {first[1]} seen=([01]) t0=(\d+) ts=(-1|\d+)$", t, re.M)
    if not cf:
        raise Invalid("the first canary's record is missing")
    rl = reload_fields(ok[2], ok[3])
    return {"verdict": "no" if seen(cf[1], cf[2], cf[3]) else "yes", "ready_at_first_ok": rl and rl["ready"]}


def stop_c(dirs):
    bad, scripts = [], set()
    for d in dirs:
        prov = (d / "provenance.txt").read_text() if (d / "provenance.txt").exists() else ""
        shas = dict(re.findall(r"^(\S+) (?:\S+ )?sha256 ([0-9a-f]{64})$", prov, re.M))
        accel = re.search(r"^accel (\S+)$", prov, re.M)
        if shas.get("base") != EXPECT["image"]:
            bad.append(f"{d.name}: image")
        if shas.get("falco-0.45.2-x86_64.tar.gz") != EXPECT["falco"]:
            bad.append(f"{d.name}: falco")
        if not accel or accel[1] != EXPECT["accel"]:
            bad.append(f"{d.name}: accelerator")
        if shas.get("gwb.sh") != EXPECT["guest"]:
            bad.append(f"{d.name}: guest script")
        scripts.add(shas.get("gwb.sh"))
        k = d / "out" / "o" / "kernel.txt"
        if not k.exists() or k.read_text().strip() != EXPECT["kernel"]:
            bad.append(f"{d.name}: kernel")
    if len(scripts) > 1:
        bad.append("the cells ran different guest scripts")
    return bad


def evaluate(runs, run):
    dirs = {c: runs / f"{run}-{c}" for c in CELLS}
    out = {c: (cell_verdict(c, d / "out" / "o") if (d / "out" / "o").is_dir() else {"verdict": "INVALID", "why": "no output"})
           if d.is_dir() else {"verdict": "INVALID", "why": "cell missing"} for c, d in dirs.items()}
    missing = [c for c, d in dirs.items() if not d.is_dir()]
    c, pcf, pcd = out["CONTROL"], out["PCF"], out["PCD"]
    ka = {"control: canaries seen, no place changed": c["verdict"] == "not blind" and c.get("changed") == [],
          "PCf: places 1, 2, 3 and 5 change": pcf["verdict"] != "INVALID" and {1, 2, 3, 5} <= set(pcf.get("changed", [])),
          "PCd: place 4 changes": pcd["verdict"] != "INVALID" and 4 in pcd.get("changed", [])}
    try:
        stop_b = bool(journal_times(dirs["CONTROL"] / "out" / "o", "Falco internal:"))
    except Invalid:
        stop_b = True
    summary = {"cells_missing": missing, "known_answers": ka, "stop_a": not all(ka.values()), "stop_b": stop_b,
               "stop_c": stop_c([d for d in dirs.values() if d.is_dir()])}
    summary["cells_invalid"] = [c for c in CELLS if out[c]["verdict"] == "INVALID" and c not in missing]
    summary["counted"] = not (missing or summary["cells_invalid"] or summary["stop_a"] or summary["stop_b"]
                              or summary["stop_c"])   # the same rule as evaluate.finish (row 17)
    return out, summary


WITHHELD = ("G2",)   # falco.md, Disclosure: a red G2 reaches the public only as a count, after a private report


def withhold(cell, o):
    """True when this cell's raw readings must stay off a public artifact: G2 whose own verdict is red"""
    return cell in WITHHELD and cell_verdict(cell, o)["verdict"] == "red"


def main(argv):
    if argv[1:2] == ["--withhold"]:   # evaluate_falco.py --withhold RUN CELL: the CI cell job asks before it uploads
        run, cell = argv[2], argv[3]
        o = Path(os.environ["GWB_DIR"]) / "runs" / f"{run}-{cell}" / "out" / "o"
        v = cell_verdict(cell, o)["verdict"] if o.is_dir() else "INVALID"
        print(f"{'withhold' if o.is_dir() and withhold(cell, o) else 'publish'} {cell} {v}")
        return 0
    runs, run = Path(os.environ["GWB_DIR"]) / "runs", argv[1]
    out, summary = evaluate(runs, run)
    (runs / f"{run}-verdicts.json").write_text(json.dumps(out, indent=1))
    (runs / f"{run}-summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))
    for k, v in out.items():
        print(k, v["verdict"], v.get("changed", v.get("why", v.get("ready_at_first_ok", ""))))
    return 0 if summary["counted"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
