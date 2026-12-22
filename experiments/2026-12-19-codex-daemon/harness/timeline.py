#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): it draws the same timeline, but needs a package outside the standard library; this writes a small SVG by hand.
"""A timeline of the daemon's contacts from the proxy log, as a small SVG that reads on light and dark backgrounds
(dark text on a white card). x: minutes after `codex app-server daemon start`; rows: ab.chatgpt.com,
releases.openai.com, chatgpt.com, and all other names; one mark per connection, the kB down next to each
releases.openai.com mark; dashed lines at the start and at `daemon stop`. Standard library only.

  python3 -I timeline.py <run directory> [--start EPOCH] [--stop EPOCH] > timeline.svg

The start and stop come from the run's out/o/daemon-start-at.txt and stop-at.txt; while a run is still going they are
not there yet, so --start (and, if wanted, --stop) give them, and the chart ends at the last connection."""
import argparse
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROWS = ("ab.chatgpt.com", "releases.openai.com", "chatgpt.com", "other names")
SECOND, MARK, GRID = "#57606a", "#e8590c", "#8c959f"


def epoch(path):
    return int(path.read_text().split()[0]) if path.exists() else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--start", type=int)
    ap.add_argument("--stop", type=int)
    a = ap.parse_args()
    run = Path(a.run)
    o = run / "out" / "o"
    start = a.start or epoch(o / "daemon-start-at.txt")
    stop = a.stop or epoch(o / "stop-at.txt")
    if start is None:
        sys.exit("no daemon start time: give --start while the run is going")
    net = [json.loads(x) for x in (run / "net.jsonl").read_text().splitlines() if x.strip()]
    net = [r for r in net if r.get("name") and r["t"] >= start - 2]
    if not net:
        sys.exit("no connection after daemon start: nothing to draw")
    last = max(r["t"] for r in net)
    end_min = max(last - start, (stop - start + 600) if stop else 0) / 60
    end_min = max(5, end_min * 1.03)
    LEFT, TOP, ROW, W = 165, 46, 38, 525
    scale = W / end_min
    x = lambda t: LEFT + (t - start) / 60 * scale  # noqa: E731
    base = TOP + ROW * len(ROWS)
    width, height = LEFT + W + 30, base + 50
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" font-size="13" fill="#1f2328">',
           f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="8" fill="#ffffff" stroke="#d0d7de"/>']
    for t, label in ((start, "daemon start"), (stop, "daemon stop")):
        if t:
            end = x(t) > LEFT + W - 90   # the label would run off the card
            out.append(f'<line x1="{x(t):.1f}" y1="{TOP - 14}" x2="{x(t):.1f}" y2="{base}" stroke="{SECOND}" stroke-dasharray="4 3"/>')
            out.append(f'<text x="{x(t) + (-4 if end else 4):.1f}" y="{TOP - 20}" text-anchor="{"end" if end else "start"}" '
                       f'fill="{SECOND}">{label}</text>')
    for i, name in enumerate(ROWS):
        y = TOP + ROW * i + ROW / 2
        out.append(f'<text x="{LEFT - 18}" y="{y + 4}" text-anchor="end">{escape(name)}</text>')
        out.append(f'<line x1="{LEFT}" y1="{y}" x2="{LEFT + W}" y2="{y}" stroke="{GRID}" stroke-opacity="0.35"/>')
        rows = [r for r in net if (r["name"] == name) or (name == "other names" and r["name"] not in ROWS)]
        for r in rows:
            down = r.get("down", 0)
            tip = f'{escape(r["name"])}: {(r["t"] - start) / 60:.1f} min, {down / 1000:.1f} kB down'
            out.append(f'<circle cx="{x(r["t"]):.1f}" cy="{y}" r="4" fill="{MARK}" fill-opacity="0.85"><title>{tip}</title></circle>')
        if name == "releases.openai.com":   # one label per contact: connections less than a minute apart are summed
            groups = []
            for r in sorted(rows, key=lambda r: r["t"]):
                if groups and r["t"] - groups[-1][-1]["t"] <= 60:
                    groups[-1].append(r)
                else:
                    groups.append([r])
            for g in groups:
                kb = sum(r.get("down", 0) for r in g) / 1000
                out.append(f'<text x="{x(g[0]["t"]):.1f}" y="{y - 10}" text-anchor="middle" fill="{SECOND}" '
                           f'stroke="#ffffff" stroke-width="4" paint-order="stroke">'
                           f'{kb:.0f} kB</text>')
    step = next(s for s in (1, 2, 5, 10, 30, 60, 120) if end_min / s <= 14)
    for m in range(0, int(end_min) + 1, step):
        xm = LEFT + m * scale
        out.append(f'<line x1="{xm:.1f}" y1="{base}" x2="{xm:.1f}" y2="{base + 4}" stroke="{GRID}"/>')
        out.append(f'<text x="{xm:.1f}" y="{base + 18}" text-anchor="middle" fill="{SECOND}">{m}</text>')
    out.append(f'<text x="{LEFT + W / 2}" y="{base + 38}" text-anchor="middle" fill="{SECOND}">minutes after daemon start</text>')
    out.append("</svg>")
    print("\n".join(out))


if __name__ == "__main__":
    main()
