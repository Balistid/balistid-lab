# Existing tool: ausearch and aureport (audit userspace): they read auditd's log, not Laurel's records, and follow no reader to its ancestors.
"""Who do Laurel's records and the decoy service name as a decoy's reader, against readers the harness started itself.

A read counts by the open of the decoy in its time window. "Direct parent" is right when SPAWNED_BY carries the record's
own ppid and the program the harness knows to be there; "starter" is the running process that had the read done, found
by following PPID.EVENT_ID through the stored exec records.

Chains (who3, who4): from the read up to the program that had it done, with the records of Laurel's file only. By links:
the parent's exec record is the one PPID.EVENT_ID names. By pid: where that is missing, the newest earlier record of the
process in ppid. A program is named when it is the exe of a record on the way or of its SPAWNED_BY; a SPAWNED_BY with the
record's own pid is that process before its exec."""
import bisect
import collections
import datetime
import json
import re
import statistics
import sys
from pathlib import Path

# kind of reader: (reader, direct parent, starter that keeps running or None, unit it runs in)
TRUTH = {
    "svc-main": ("cat", "systemd", None, "rdsvc"),
    "svc-child": ("cat", "bash", None, "rdkid"),
    "scope-child": ("cat", "bash", None, "rdscp"),
    "kept-parent": ("cat", "bash", "python3", "rdkept"),
    "kept-reader": ("python3", "python3", "python3", "rdkept"),
}
NONE = "none"  # the control window: nobody reads
FORKED = {"who1"}  # its svc-main was `bash -c "cat x > /dev/null"`, where bash 5.3 forks: cat's parent is bash
AGENTS = {"claude": "claude", "codex": "codex", "plain": None}
TOP = "lab-agent"


def base(path):
    return re.sub(r"^python3\.\d+$", "python3", str(path or "?").rsplit("/", 1)[-1])


def spread(values):
    return {"n": len(values), "median": round(statistics.median(values), 2), "max": round(max(values), 2)} if values else {"n": 0}


def readers(run):
    wins = [(g, int(i), float(a), float(b), int(rc)) for g, i, a, b, rc in (ln.split() for ln in (run / "windows.txt").read_text().splitlines())]
    if {w[0] for w in wins} != set(TRUTH) | {NONE}:
        raise ValueError("windows.txt does not hold every kind of reader and the control")
    stamps = {}
    for ln in (run / "stamps.txt").read_text().splitlines():
        t, tag, event = ln.split()
        stamps.setdefault((tag, event), float(t))
    said = {}
    for ln in (run / "service-masked.txt").read_text().splitlines():
        if '"decoy: touched"' in ln:
            x = json.loads(ln[ln.index("{"):])
            said.setdefault(x["ids"]["pid"], []).append((datetime.datetime.fromisoformat(x["time"]).timestamp(), base(x["parent"])))
    records = [json.loads(ln) for ln in (run / "laurel-masked.jsonl").read_text().splitlines()]
    execs = {r["ID"]: r["SYSCALL"] for r in records if r["SYSCALL"]["SYSCALL"] in ("execve", "execveat")}
    opens = sorted((r for r in records if r["SYSCALL"]["SYSCALL"].startswith("open")), key=lambda r: float(r["ID"].split(":")[0]))
    # who4 also ran the agents' chains: their reads have windows of their own and are no strays
    other = [tuple(map(float, ln.split()[2:4])) for ln in (run / "windows-agent.txt").read_text().splitlines()] if (run / "windows-agent.txt").exists() else []
    found, outside = {}, 0
    for r in opens:
        sc, t = r["SYSCALL"], float(r["ID"].split(":")[0])
        key = next(((g, i) for g, i, a, b, _ in wins if a - 0.002 <= t <= b + 0.002), None)
        if key is None or key[0] == NONE:
            outside += not any(a - 0.002 <= t <= b + 0.002 for a, b in other)
            continue
        after = said.get(str(sc["pid"]), [])
        at = next((k for k, x in enumerate(after) if x[0] >= t), None)
        line = after.pop(at) if at is not None else None
        chain, up = [], execs.get((sc.get("PPID") or {}).get("EVENT_ID"))
        while up is not None and len(chain) < 8:
            chain.append(base(up["exe"]))
            up = execs.get((up.get("PPID") or {}).get("EVENT_ID"))
        by = sc.get("SPAWNED_BY") or {}
        found.setdefault(key, {"reader": base(sc["exe"]), "by": base(by.get("exe")), "by_is_ppid": by.get("pid") == sc["ppid"], "chain": chain,
                               "unit": (sc.get("PID") or {}).get("systemd_service") or [], "line": line, "t": t,
                               "a": stamps.get(("a", r["ID"])), "l": stamps.get(("l", r["ID"]))})
    groups = {}
    for g, (reader, parent, starter, unit) in TRUTH.items():
        parent = "bash" if g == "svc-main" and run.name in FORKED else parent
        got = [found[g, w[1]] for w in wins if w[0] == g and (g, w[1]) in found]
        groups[g] = {
            "reads": sum(w[0] == g and w[4] == 0 for w in wins), "records": len(got),
            "reader": sum(x["reader"] == reader for x in got),
            "direct_parent": sum(x["by"] == parent and x["by_is_ppid"] for x in got),
            "parent_unknown": sum(x["by"] == "?" for x in got),
            "service_says": {n: sum((x["line"][1] if x["line"] else "no line") == n for x in got) for n in sorted({x["line"][1] if x["line"] else "no line" for x in got})},
            "starter_by_links": None if starter is None or g == "kept-reader" else sum(starter in x["chain"] for x in got),
            "unit": sum(any(u.startswith(unit) for u in x["unit"]) for x in got)}
    f = list(found.values())
    return {"groups": groups, "records_outside_reads": outside, "failed_reads": sum(w[4] != 0 for w in wins), "delay_s": {
        "event to auditd's log": spread([x["a"] - x["t"] for x in f if x["a"]]), "event to Laurel's log": spread([x["l"] - x["t"] for x in f if x["l"]]),
        "Laurel's log to the service's line": spread([x["line"][0] - x["l"] for x in f if x["l"] and x["line"]]),
        "event to the service's line": spread([x["line"][0] - x["t"] for x in f if x["line"]])}}


def climb(read, by_id, by_pid, use_pid, hide=()):
    """Programs named on the way, the records used, and how the way ended."""
    named, used, r = [], [read], read
    for _ in range(30):
        sc = r["SYSCALL"]
        by, pp = sc.get("SPAWNED_BY") or {}, sc.get("PPID") or {}
        if by.get("exe"):
            named.append((base(by["exe"]), by.get("pid"), "EVENT_ID" if "EVENT_ID" in by else "START_TIME" if "START_TIME" in by else "neither"))
        up = by_id.get(pp.get("EVENT_ID"))
        if up is not None and up["ID"] in hide:
            up = None
        if up is None and use_pid:
            at = [x for x in by_pid.get(sc["ppid"], []) if x["at"] < r["at"] and x["ID"] not in hide]
            up = at[-1] if at else None
        if up is None or up in used:
            why = "EVENT_ID not in the file" if pp.get("EVENT_ID") else "START_TIME" if "START_TIME" in pp else "no PPID entry"
            return named, used, why
        used.append(up)
        named.append((base(up["SYSCALL"]["exe"]), up["SYSCALL"]["pid"], "record"))
        r = up
    return named, used, "30 steps"


def chains(run):
    wins = [(g, int(i), float(a), float(b), int(rc)) for g, i, a, b, rc in (ln.split() for ln in (run / "windows-agent.txt").read_text().splitlines())]
    recs = [json.loads(ln) for ln in (run / "records.jsonl").read_text().splitlines()]
    recs = [r for r in recs if "pid" in r["SYSCALL"]]
    by_id, by_pid = {r["ID"]: r for r in recs}, collections.defaultdict(list)
    for r in recs:
        by_pid[r["SYSCALL"]["pid"]].append(r)
    top = {r["ID"] for r in recs if base(r["SYSCALL"]["exe"]) == TOP}
    reads = sorted((float(r["ID"].split(":")[0]), k) for k, r in enumerate(recs) if r["decoy"] and r["SYSCALL"]["SYSCALL"].startswith("open"))
    times = [t for t, _ in reads]
    out = {}
    for group in dict.fromkeys(w[0] for w in wins):
        agent, res = AGENTS[group.split("-")[0]], collections.Counter()
        ends, last, back, depth, n = collections.Counter(), collections.Counter(), [], collections.Counter(), 0
        for g, i, a, b, rc in wins:
            if g != group or i == 0:
                continue
            res["reads"] += rc == 0
            k = bisect.bisect_left(times, a - 0.002)
            if k == len(times) or times[k] > b + 0.002:
                res["no record"] += 1
                continue
            r = recs[reads[k][1]]
            n += 1
            named, used, why = climb(r, by_id, by_pid, False)
            names = [x[0] for x in named]
            res["agent by links"] += agent in names
            res["top by links"] += TOP in names
            res["agent in SPAWNED_BY of the read itself"] += base((r["SYSCALL"].get("SPAWNED_BY") or {}).get("exe")) == agent
            nm2 = [x[0] for x in climb(r, by_id, by_pid, True)[0]]
            res["agent by pid"] += agent in nm2
            res["top by pid"] += TOP in nm2
            res["top by links, its own record hidden"] += TOP in [x[0] for x in climb(r, by_id, by_pid, False, hide=top)[0]]
            ends[why] += 1
            last[" ".join(str(x) for x in (named[-1][0], named[-1][2])) if named else "nobody"] += 1
            depth[" <- ".join([base(r["SYSCALL"]["exe"])] + names)] += 1
            back.append(r["at"] - min(x["at"] for x in used))
        out[group] = {"records": n, **res, "the way ends at": dict(ends), "last named": dict(last), "bytes back, max": max(back, default=None),
                      "ways": dict(depth.most_common(4))}
    return out


def rescore(data, runs, _external):
    if not runs:
        raise ValueError("no runs")
    out = {}
    for r in runs:
        d = data / r
        out[r] = ({"readers": readers(d)} if (d / "windows.txt").exists() else {}) | ({"chains": chains(d)} if (d / "windows-agent.txt").exists() else {})
        if not out[r]:
            raise ValueError(f"{r}: no windows file")
    return {"n": len(runs), "scores": out}


if __name__ == "__main__":
    print(json.dumps(rescore(Path(sys.argv[1]), sys.argv[2:], {}), indent=1))
