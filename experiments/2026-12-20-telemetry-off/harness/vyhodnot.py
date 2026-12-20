#!/usr/bin/env python3
# Existing tool: Wireshark's conversation statistics (https://www.wireshark.org): it needs packet captures; the lab has the proxy's connection log, the guest's DNS log and process samples, so this counts from those.
"""telemetry-off: one table per run from its stored readings. For the session (session-start to session-end) and the
idle watch (session-end to snapshot C): connections, bytes up and down per host name (proxy log), DNS names
asked (guest resolver), the uid-1000 processes alive in the idle watch, and the size of the tool's home folders at
snapshots B (60 s after the session) and C (the end). Exits non-zero, with no table, on a run that failed or has no
samples. Standard library only.

  python3 -I vyhodnot.py <run directory> [<run directory> ...]"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def table(run):
    o = run / "out" / "o"
    if (o / "FAIL.txt").exists():
        sys.exit(f"{run.name}: FAIL.txt: {(o / 'FAIL.txt').read_text().strip()}")
    tool, mode, idle = (o / "cell.txt").read_text().split()
    t0 = int((o / "session-start.txt").read_text().split()[0])
    t1 = int((o / "session-end.txt").read_text().split()[0])
    samples = [json.loads(x) for x in (o / "proc.jsonl").read_text().splitlines() if x.strip()]
    if not samples:
        sys.exit(f"{run.name}: no process samples")
    # the idle watch ends at snapshot C; after it the guest only runs `<tool> --version` and packs up
    t2 = int((o / "snap" / "C" / "t.txt").read_text().split()[0])
    netf = run / "net.jsonl"
    net = [json.loads(x) for x in netf.read_text().splitlines() if x.strip()] if netf.exists() else []
    dns = [json.loads(x) for x in (o / "dns.jsonl").read_text().splitlines() if x.strip()] \
        if (o / "dns.jsonl").exists() else []
    out = [f"## {run.name}: {tool}, {mode}, idle {idle} s, version {re.search(r'\d+\.\d+\.\d+', (o / 'version.txt').read_text()).group()}",
           f"proxy log: {'yes' if netf.exists() else 'none (offline run)'}; session {t1 - t0} s; "
           f"samples after the session {sum(1 for s in samples if s['t'] > t1)}", ""]
    for label, a, b in (("session", t0, t1), ("idle watch", t1, t2)):
        per = defaultdict(lambda: [0, 0, 0])
        for r in net:   # proxy.py sets "t" when the connection opens ("s" is its length): count it where it opened
            opened = r["t"]
            if r.get("name") and a <= opened < b:
                per[r["name"]][0] += 1
                per[r["name"]][1] += r.get("up", 0)
                per[r["name"]][2] += r.get("down", 0)
        names = sorted({d["name"] for d in dns if a <= d["t"] < b})
        out.append(f"{label}: {sum(v[0] for v in per.values())} connections, "
                   f"{sum(v[1] for v in per.values())} B up, {sum(v[2] for v in per.values())} B down")
        out += [f"- {n}: {c} connections, {u} B up, {d} B down" for n, (c, u, d) in sorted(per.items())]
        refused = Counter(r.get("outcome") for r in net if not r.get("name") and a <= r["t"] < b)
        if refused:   # proxy.py turns a connection away before reading a name, e.g. when its 16 slots are taken
            out.append("- turned away by the proxy, no name read: " +
                       ", ".join(f"{c} ({o})" for o, c in sorted(refused.items(), key=lambda x: str(x[0]))))
        out.append(f"- DNS names asked: {', '.join(names) or 'none'}")
    alive = sorted({" ".join(p["args"][:3]) for s in samples if t1 + 60 < s["t"] <= t2 for p in s["procs"]})
    out.append("processes of uid 1000 alive from 60 s after the session to C: " + ("; ".join(alive) or "none"))
    for snap in ("B", "C"):
        du = o / "snap" / snap / "du.txt"
        out.append(f"home folders at {snap}: " + (" ".join(du.read_text().split()) if du.exists() else "missing"))
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print("\n".join(table(Path(r)) for r in sys.argv[1:]))
