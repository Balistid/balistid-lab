#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): it draws charts but is not in the standard library; this draws
# one small bar chart from vyhodnot.py's own reading of the runs, so the numbers in the chart are the evaluator's.
"""proxy-env chart: one row per tool, the connections of the session that went through the explicit proxy (a bar,
split by host name) against those nftables logged around it (a number in the accent colour). Every number comes from
the run folders the same way vyhodnot.py reads them.

  python3 -I proxy_chart.py --runs <runs directory> --out proxy.svg"""
import argparse
import importlib.util
from collections import Counter
from html import escape
from pathlib import Path

# as telemetry-off's chart: dark ink on the white card, so one set reads on light and dark pages
TEXT, SECOND, MARK = "#1f2328", "#57606a", "#6e7781"
ACCENT_TEXT = "#bc4c00"
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
TOOLS = (("claude", "Claude Code 2.1.353"), ("codex", "Codex CLI 0.179.0"), ("gemini", "Gemini CLI 0.74.1"),
         ("copilot", "Copilot CLI 1.0.129"), ("opencode", "opencode 1.19.6"))


def evaluator():
    spec = importlib.util.spec_from_file_location("vyhodnot", Path(__file__).with_name("vyhodnot.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def reading(ev, run):
    o = run / "out" / "o"
    t0, t1 = int((o / "session-start.txt").read_text()), int((o / "session-end.txt").read_text())
    t2 = int((o / "snap" / "C" / "t.txt").read_text().split()[0])
    control = int((o / "control.txt").read_text().split()[0])
    hosts = Counter(r["target"].rsplit(":", 1)[0] for r in ev.jsonl(o / "connect.jsonl")
                    if t0 <= r["t"] < t2 and r["method"] == "CONNECT")
    around = [h for h in ev.direct(o, control) if t0 <= h[0] < t2]
    return hosts, len(around)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    ev = evaluator()
    rows = [(name, *reading(ev, a.runs / f"prx-{tool}-proxy")) for tool, name in TOOLS]
    total_around = sum(r[2] for r in rows)
    kept = sum(1 for r in rows if r[2] == 0)
    title = f"With HTTPS_PROXY set, {kept} of {len(rows)} tools sent every connection seen through the proxy"
    W, X0, top, scale = 760, 180, 102, 22.0
    body = [f'<text x="20" y="28" font-size="16" font-weight="600" fill="{TEXT}">{escape(title)}</text>',
            f'<text x="20" y="52" font-size="13" fill="{SECOND}">Connections in a 180 s session at the first screen and '
            f'a 600 s idle watch, no login, one run per tool.</text>',
            f'<text x="20" y="70" font-size="13" fill="{SECOND}">Bar: through the proxy, by host. Orange number: around '
            f'it.</text>']
    y = top
    for name, hosts, around in rows:
        body.append(f'<text x="20" y="{y + 15}" font-size="13" font-weight="600" fill="{TEXT}">{escape(name)}</text>')
        x = X0
        for i, (host, n) in enumerate(sorted(hosts.items(), key=lambda kv: -kv[1])):
            w = n * scale
            body.append(f'<rect x="{x:.1f}" y="{y + 2}" width="{max(w - 1.5, 1):.1f}" height="16" fill="{MARK}" '
                        f'fill-opacity="{0.9 - 0.15 * (i % 4):.2f}"><title>{escape(host)}: {n}</title></rect>')
            x += w
        label = ", ".join(f"{h} {n}" for h, n in sorted(hosts.items(), key=lambda kv: -kv[1]))
        body.append(f'<text x="{x + 8:.1f}" y="{y + 15}" font-size="13" fill="{TEXT}">{sum(hosts.values())}</text>')
        parts, line = [], ""
        for item in label.split(", "):
            if line and len(line) + len(item) > 70:
                parts.append(line + ","); line = item
            else:
                line = f"{line}, {item}" if line else item
        parts.append(line)
        for k, text in enumerate(parts):
            body.append(f'<text x="{X0}" y="{y + 36 + 17 * k}" font-size="13" fill="{SECOND}">{escape(text)}</text>')
        body.append(f'<text x="{W - 20}" y="{y + 15}" font-size="13" font-weight="600" text-anchor="end" '
                    f'fill="{ACCENT_TEXT}">{around} around</text>')
        y += 54 + 17 * (len(parts) - 1)
    H = y + 42
    body.append(f'<text x="20" y="{H - 30}" font-size="12" fill="{SECOND}">Around the proxy: new connections of the '
                f'tool\'s user that nftables logged inside 10.0.2.0/24,</text>')
    body.append(f'<text x="20" y="{H - 14}" font-size="12" fill="{SECOND}">other than the proxy and the resolver; '
                f'{total_around} in all.</text>')
    a.out.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}>\n'
                     f'<title>{escape(title)}</title>\n'
                     f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="8" fill="#ffffff" stroke="#d0d7de"/>\n'
                     + "\n".join(body) + "\n</svg>\n")
    print(title)


if __name__ == "__main__":
    main()
