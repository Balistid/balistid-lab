# Existing tool: jq (https://jqlang.org): it counts JSON lines, but does not join the samples, the inventory and the proxy log against the frozen prediction's thresholds.
"""Scores one codex-daemon run (row 22) against the prediction frozen in RESEARCH-radek.md (ZAMEK.sha256).

  python3 -I secti.py <run directory>     (the boot.py run dir: net.jsonl from proxy.py, out/o/ from the guest)

Prints a Markdown table: each predicted claim, what was observed, and whether it came out as predicted; then the
"worth publishing" triggers. The meaning of the prediction's vague words is fixed here, before the run:
- the daemon: a uid-1000 process with "--managed-daemon" among its first arguments, or (19 Dec, after cdw-test1) the
  managed copy run as `app-server --listen`; the updater: one with
  "pid-update-loop". "Outlive the session": both seen in a sample at least 30 s after session-end.txt.
- "about 5 minutes" / "about every hour": some name has a first proxy contact 3 to 8 min after the daemon started
  (daemon-start-at.txt in v2, else its first sample), and the median gap between its contacts from there on is 45 to
  75 min (at least 3 contacts; connections less than a minute apart are one contact, 19 Dec).
- hosts: distinct non-empty names in net.jsonl from the daemon's first sample on (19 Dec: the session's own connections
  before it are not the daemon's; refused ones included: the guest asked for them); the four groups are
  the suffixes openai.com, chatgpt.com, github.com or githubusercontent.com, and npmjs.org or npmjs.com.
- a release copy: ~/.codex/packages/app-server-daemon/releases/<version>[-<target triple>]/ in the last inventory before the stop, its
  bytes summed. A newer stable release is "seen" if a version other than 0.179.0 is there.
- idle CPU: CPU ticks (100 per second) of the daemon processes between 60 s after the session and the stop, over that
  time, as % of one core; RSS: the median of the daemon's samples in the same window.
- after the stop: uid-1000 processes in the samples 480 to 590 s after stop-at.txt.
- "downloaded": the sum of "down" in net.jsonl."""
import json
import re
import statistics
import sys
from pathlib import Path

GROUPS = (("openai.com",), ("chatgpt.com",), ("github.com", "githubusercontent.com"), ("npmjs.org", "npmjs.com"))
REL = "/.codex/packages/app-server-daemon/releases/"
MB = 1000 * 1000


def jsonl(p):
    return [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()] if Path(p).exists() else []


def num(p):
    return int(Path(p).read_text().split()[0])


def in_groups(name):
    return any(name == s or name.endswith("." + s) for g in GROUPS for s in g)


def is_daemon(pr):
    """0.179.0's daemon is `<…/app-server-daemon/releases/…/codex> app-server --listen unix:// …` (cdw-test1, 19 Dec);
    its first five arguments, which the sampler keeps, do not include --managed-daemon"""
    a = pr["args"]
    return "--managed-daemon" in a or (len(a) > 2 and "/app-server-daemon/" in a[0] and a[1] == "app-server" and "--listen" in a)


def is_updater(pr):
    return "pid-update-loop" in pr["args"]


def score(run):
    run = Path(run)
    o = run / "out" / "o"
    net, samples = jsonl(run / "net.jsonl"), jsonl(o / "proc.jsonl")
    # empty data is an error, never a result (lab rule, 19 Dec 2026)
    if (o / "FAIL.txt").exists():
        raise SystemExit(f"the run failed in the guest: {(o / 'FAIL.txt').read_text().strip()}")
    if not samples or not any(is_daemon(p) for s in samples for p in s["procs"]):
        raise SystemExit("no process samples, or none with the daemon: no result")
    if not net:
        raise SystemExit("net.jsonl is empty: the proxy logged no connection, no result")
    s_end, stop = num(o / "session-end.txt"), num(o / "stop-at.txt")
    rows, worth = [], []

    def row(claim, observed, ok):
        rows.append((claim, observed, {True: "as predicted", False: "not as predicted", None: "not testable"}[ok]))

    # 1 start and outlive
    later = [s for s in samples if s["t"] >= s_end + 30]
    d_seen = [s["t"] for s in samples if any(is_daemon(p) for p in s["procs"])]
    d_after = any(is_daemon(p) for s in later for p in s["procs"])
    u_after = any(is_updater(p) for s in later for p in s["procs"])
    row("daemon and updater start without a login and outlive the session (v2: started by `codex app-server daemon start`)",
        f"daemon after the session: {'yes' if d_after else 'no'}; updater: {'yes' if u_after else 'no'}",
        d_after and u_after)
    if not d_seen:
        worth.append("the daemon did not start without a login")

    # 2 cadence
    # v2 starts the daemon by command: its connections begin at daemon-start-at.txt, a few seconds before the first sample
    t_daemon = num(o / "daemon-start-at.txt") if (o / "daemon-start-at.txt").exists() else min(d_seen) if d_seen else None
    by_name = {}
    for r in net:   # the session has ended before `daemon start`: what comes after the daemon's first sample is its own
        if r.get("name") and (t_daemon is None or r["t"] >= t_daemon):
            by_name.setdefault(r["name"], []).append(r["t"])
    best = None
    for name, ts in sorted(by_name.items()):
        ts = sorted(ts)
        ts = [t for i, t in enumerate(ts) if i == 0 or t - ts[i - 1] > 60]   # connections within a minute are one contact
        if t_daemon is None or len(ts) < 3:
            continue
        first = (ts[0] - t_daemon) / 60
        gaps = [(b - a) / 60 for a, b in zip(ts, ts[1:])]
        med = statistics.median(gaps)
        cand = (3 <= first <= 8 and 45 <= med <= 75, name, first, med, len(ts))
        best = max(best, cand) if best else cand
    if best:
        row("first update check at about 5 min, then about hourly",
            f"{best[1]}: first {best[2]:.1f} min after the daemon, median gap {best[3]:.1f} min, {best[4]} contacts",
            best[0])
    else:
        row("first update check at about 5 min, then about hourly", "no name with 3 or more connections", False)

    # 3 hosts
    names = sorted(by_name)
    outside = [n for n in names if not in_groups(n)]
    row("2 to 6 distinct names, all in the four groups", f"{len(names)}: {', '.join(names) or 'none'}",
        2 <= len(names) <= 6 and not outside)
    if outside:
        worth.append(f"hosts outside the four groups: {', '.join(outside)}")

    # 4 release copies
    invs = sorted((int(p.stem), p) for p in (o / "inv").glob("*.tsv") if int(p.stem) <= stop)
    vers = {}
    if invs:
        for line in invs[-1][1].read_text().splitlines():
            size, _, path = line.partition("\t")
            if REL in path:
                v = re.sub(r"-(x86_64|aarch64)-[a-z0-9_-]+$", "", path.split(REL, 1)[1].split("/", 1)[0])
                vers[v] = vers.get(v, 0) + int(size)
    newer = {v: b for v, b in vers.items() if v != "0.179.0"}
    seen = "; ".join(f"{v}: {b / MB:.0f} MB" for v, b in sorted(vers.items())) or "no release copy"
    if newer:
        row("a newer release is downloaded and copied again (>= 300 MB) and the old copy stays", seen,
            all(b >= 300 * MB for b in newer.values()) and "0.179.0" in vers)
    else:
        row("a newer release is downloaded and copied again (>= 300 MB) and the old copy stays",
            seen + " (no newer stable release during the run)", None)

    # 5 idle CPU and RSS
    win = [s for s in samples if s_end + 60 <= s["t"] <= stop]
    ticks, rss = 0, []
    for a, b in zip(win, win[1:]):
        pa = {p["pid"]: p for p in a["procs"] if is_daemon(p)}
        for p in b["procs"]:
            if is_daemon(p) and p["pid"] in pa and p["start"] == pa[p["pid"]]["start"]:
                ticks += p["cpu"] - pa[p["pid"]]["cpu"]
    for s in win:
        rss += [p["rss"] for p in s["procs"] if is_daemon(p)]
    span = (win[-1]["t"] - win[0]["t"]) if len(win) > 1 else 0
    cpu = 100 * ticks / 100 / span if span else None
    med_rss = statistics.median(rss) / MB if rss else None
    if cpu is None or med_rss is None:
        row("idle daemon: CPU under 1 % of one core, RSS 60 to 150 MB", "no daemon samples in the window", None)
    else:
        row("idle daemon: CPU under 1 % of one core, RSS 60 to 150 MB",
            f"CPU {cpu:.2f} % over {span / 3600:.1f} h; RSS median {med_rss:.0f} MB "
            f"(min {min(rss) / MB:.0f}, max {max(rss) / MB:.0f})", cpu < 1 and 60 <= med_rss <= 150)
        if cpu > 2:
            worth.append(f"average idle CPU {cpu:.2f} % of one core")

    # 6 after the stop
    after = [s for s in samples if stop + 480 <= s["t"] <= stop + 590]
    left = sorted({" ".join(p["args"][:3]) for s in after for p in s["procs"]})
    upd_left = any(is_updater(p) for s in after for p in s["procs"])
    row("after `daemon stop` the updater keeps running",
        ("still running: " + "; ".join(left)) if left else ("nothing" if after else "no samples after the stop"),
        upd_left if after else None)
    if left:
        worth.append("`daemon stop` leaves running: " + "; ".join(left))

    down = sum(r.get("down", 0) for r in net)
    down_d = sum(r.get("down", 0) for r in net if t_daemon is not None and r["t"] >= t_daemon)
    if down > 500 * MB:
        worth.append(f"{down / MB:.0f} MB downloaded in the run")
    return rows, worth, down, down_d


def main():
    rows, worth, down, down_d = score(sys.argv[1])
    print("| claim (row 22) | observed in 1 run | result |\n|---|---|---|")
    for c, o, r in rows:
        print(f"| {c} | {o} | {r} |")
    print(f"\nDownloaded through the proxy: {down / MB:.0f} MB in the run, {down_d / MB:.0f} MB from the daemon's first sample on.")
    print("\nWorth publishing (row 22's triggers): " + ("; ".join(worth) if worth else "none of the triggers"))


if __name__ == "__main__":
    main()
