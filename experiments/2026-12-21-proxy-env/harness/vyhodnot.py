#!/usr/bin/env python3
# Existing tool: mitmproxy (https://mitmproxy.org): it would log a proxy's requests, but the runs already keep the
# guest proxy's log, the nftables log and the exit proxy's log; this lines them up.
"""proxy-env: what one run's tool sent through the explicit proxy and what went around it. For the session
(session-start to session-end) and the idle watch (to snapshot C): the requests the guest proxy saw (connect.jsonl:
CONNECTs by target, and any other request, which it refused), the connections of uid 1000 that nftables logged as not
going to the proxy or the resolver (direct.txt; the positive control to 127.0.0.1:9 before the session is left out),
split into loopback and leaving the guest, with the process the socket samples show for that peer if one does, the
host names the lab's exit proxy saw (net.jsonl) and the names asked of the guest resolver. Exits non-zero, with no
table, on a run that failed. Standard library only.

  python3 -I vyhodnot.py <run directory> [<run directory> ...]"""
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path

LOG = re.compile(r"^(\S+) .*tele-direct .*DST=(\S+) .*PROTO=(\w+)(?: .*DPT=(\d+))?")


def jsonl(path):
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def direct(o, control):
    """[(t, dst, proto, port)] from the nftables log, without the control connection"""
    out = []
    for line in (o / "direct.txt").read_text().splitlines() if (o / "direct.txt").exists() else []:
        m = LOG.match(line)
        if not m:
            continue
        t = datetime.datetime.fromisoformat(m.group(1)).timestamp()
        dst, proto, port = m.group(2), m.group(3), m.group(4) or "-"
        if dst == "127.0.0.1" and port == "9" and abs(t - control) < 5:
            continue
        out.append((t, dst, proto, port))
    return out


def owner(samples, t, dst, port):
    """process names the socket samples within 15 s show for a peer dst:port, or '?'"""
    names = set()
    for s in samples:
        if abs(s["t"] - t) <= 15:
            for line in s.get("ss", []):
                if f"{dst}:{port} " in line + " ":
                    names.update(re.findall(r'\("([^"]+)",pid=', line))
    return ",".join(sorted(names)) or "?"


def table(run):
    o = run / "out" / "o"
    if (o / "FAIL.txt").exists():
        sys.exit(f"{run.name}: FAIL.txt: {(o / 'FAIL.txt').read_text().strip()}")
    tool, mode, idle = (o / "cell.txt").read_text().split()
    t0, t1 = int((o / "session-start.txt").read_text()), int((o / "session-end.txt").read_text())
    t2 = int((o / "snap" / "C" / "t.txt").read_text().split()[0])
    control = int((o / "control.txt").read_text().split()[0])
    reqs, net, dns, samples = jsonl(o / "connect.jsonl"), jsonl(run / "net.jsonl"), jsonl(o / "dns.jsonl"), \
        jsonl(o / "proc.jsonl")
    hits = direct(o, control)
    out = [f"## {run.name}: {tool}, {mode}", f"proxy log: {'yes' if (run / 'net.jsonl').exists() else 'none (offline run)'}", ""]
    for label, a, b in (("session", t0, t1), ("idle watch", t1, t2)):
        cn = Counter(r["target"] for r in reqs if a <= r["t"] < b and r["method"] == "CONNECT")
        other = Counter(f'{r["method"]} {r["target"]}' for r in reqs if a <= r["t"] < b and r["method"] != "CONNECT")
        d = [h for h in hits if a <= h[0] < b]
        out.append(f"{label}: {sum(cn.values())} CONNECT, {sum(other.values())} other requests (refused), "
                   f"{sum(1 for h in d if not h[1].startswith('127.'))} direct leaving the guest, "
                   f"{sum(1 for h in d if h[1].startswith('127.'))} direct to loopback")
        out += [f"- via proxy {k}: {v}" for k, v in sorted(cn.items())]
        out += [f"- refused {k}: {v}" for k, v in sorted(other.items())]
        out += [f"- direct {dst}:{port}/{proto}: {n} (process: {owner(samples, t, dst, port)})"
                for (dst, proto, port), (n, t) in sorted({(h[1], h[2], h[3]): (sum(1 for x in d if x[1:] == h[1:]), h[0])
                                                          for h in d}.items())]
        exit_names = Counter(r["name"] for r in net if r.get("name") and a <= r["t"] < b)
        out.append(f"- exit proxy names: {', '.join(f'{k} {v}' for k, v in sorted(exit_names.items())) or 'none'}")
        out.append(f"- DNS names asked: {', '.join(sorted({x['name'] for x in dns if a <= x['t'] < b})) or 'none'}")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print("\n".join(table(Path(a)) for a in sys.argv[1:]), end="")
