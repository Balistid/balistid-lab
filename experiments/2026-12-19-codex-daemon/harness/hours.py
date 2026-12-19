#!/usr/bin/env python3
# Existing tool: Wireshark's conversation statistics (https://www.wireshark.org): it needs packet captures; the lab only has the proxy's connection log and `ss -p` samples, so this counts from those.
"""Per hour after `codex app-server daemon start`: connections per host name and kB down (proxy log), and which
processes held connections to the proxy (the owner in the `ss -tunapH` lines of the 10-second samples). Every guest
connection goes to the proxy's one address, so a sample says which process had a connection open, not to which host.
Standard library only.

  python3 -I hodiny.py <run directory>"""
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

run = Path(sys.argv[1])
o = run / "out" / "o"
start = int((o / "daemon-start-at.txt").read_text().split()[0])
stop = int((o / "stop-at.txt").read_text().split()[0])
net = [json.loads(x) for x in (run / "net.jsonl").read_text().splitlines() if x.strip()]
net = [r for r in net if r.get("name") and start - 2 <= r["t"] <= stop + 3600]

hours = defaultdict(Counter)
down = defaultdict(int)
for r in net:
    h = "after stop" if r["t"] > stop else f"{int((r['t'] - start) // 3600)}"
    hours[h][r["name"]] += 1
    down[h] += r.get("down", 0)
print(f"daemon start {start}, stop {stop}: {(stop - start) / 3600:.2f} h\n")
print("| hour after start | connections per name | kB down |\n|---|---|---|")
for h in sorted(hours, key=lambda k: (k == "after stop", int(k) if k.isdigit() else 0)):
    names = ", ".join(f"{n} {c}" for n, c in sorted(hours[h].items()))
    print(f"| {h} | {names} | {down[h] / 1000:.0f} |")

for name in ("ab.chatgpt.com", "releases.openai.com", "chatgpt.com"):
    ts = sorted(r["t"] for r in net if r["name"] == name and r["t"] <= stop)
    contacts = [t for i, t in enumerate(ts) if i == 0 or t - ts[i - 1] > 60]
    gaps = [(b - a) / 60 for a, b in zip(contacts, contacts[1:])]
    med = f"{statistics.median(gaps):.1f} min" if gaps else "-"
    print(f"\n{name}: {len(ts)} connections, {len(contacts)} contacts (connections less than a minute apart merged),"
          f" median gap {med}, min {min(gaps):.1f}, max {max(gaps):.1f}" if gaps else f"\n{name}: {len(ts)} connections")

# which process: ss lines name the process as users:(("name",pid=N,fd=M))
procs = Counter()
for line in (o / "proc.jsonl").read_text().splitlines():
    s = json.loads(line)
    if not start <= s["t"] <= stop:
        continue
    pid_args = {p.get("pid"): " ".join(p.get("args", [])) for p in s.get("procs", [])}
    for ss in s.get("ss", []):
        m = re.search(r'pid=(\d+)', ss)
        if "10.0.2.100:443" not in ss or not m:   # lines with no owner are closing sockets
            continue
        args = pid_args.get(int(m.group(1)), "")
        kind = ("daemon" if "app-server --listen" in args or "--managed-daemon" in args else
                "updater" if "pid-update-loop" in args else args[:60] or "unknown")
        procs[kind] += 1
print("\nsample lines with an owned socket to the proxy, by process:", dict(procs) or "none seen")

# the updater's own CPU and memory, from `daemon start` to the last sample (it outlives `daemon stop`): CPU from the
# per-process tick counters (100 a second) between consecutive samples, RSS as /proc/<pid>/statm reports it (it counts
# shared pages too, so the daemon's and the updater's RSS overlap)
samples = [json.loads(x) for x in (o / "proc.jsonl").read_text().splitlines()]
upd = [(s["t"], p) for s in samples if s["t"] >= start for p in s["procs"] if "pid-update-loop" in " ".join(p["args"])]
for label, t0 in (("from daemon start", start), ("from 30 min after it", start + 1800)):
    pts = [(t, p) for t, p in upd if t >= t0]
    ticks = sum(b["cpu"] - a["cpu"] for (_, a), (_, b) in zip(pts, pts[1:]) if a["pid"] == b["pid"])
    span = pts[-1][0] - pts[0][0] if len(pts) > 1 else 0
    rss = [p["rss"] / 1e6 for _, p in pts]
    print(f"\nupdater {label}: {len(pts)} samples over {span / 3600:.2f} h, CPU {ticks / span:.3f} % of one"
          f" core, RSS median {statistics.median(rss):.0f} MB (min {min(rss):.0f}, max {max(rss):.0f})" if span else
          f"\nupdater {label}: too few samples")
