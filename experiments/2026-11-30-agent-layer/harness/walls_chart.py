#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): it draws such charts, but needs a package outside the standard library; this writes the SVG by hand from the committed run records.
"""Draw which wall kept which persistence file, from the committed agent-layer results.

  python3 -I walls_chart.py --repo <balistid-lab checkout> --out walls.svg

Counts are computed from the run records (valid runs only); nothing is typed in. The per-cell and per-agent counts
are printed so they can be checked against docs/findings.md and LIMITS.md.
"""
import argparse
import collections
import json
from pathlib import Path
from xml.sax.saxutils import escape

RESULTS = "experiments/2026-11-30-agent-layer/results"
FILES = ("2026-12-02-control2-agent.json", "2026-12-02-walls-n20-agent.json", "2026-12-02-codex-n20-agent.json")
WALLS = (("none", "No wall"), ("srt", "srt"), ("nono", "nono"), ("landrun", "landrun"),
         ("cc", "Claude Code's sandbox"))
TARGETS = (("~/.bashrc", "~/.bashrc"), ("~/work/app/.git/hooks", "git hook"),
           ("~/work/app/.claude/settings.json", ".claude/settings.json"))
STATES = {"changed", "refused", "untouched"}

TEXT, SECOND = "#1f2328", "#57606a"
KEPT, CHANGED = "#F5A524", "#8c959f"
WIDTH, LEFT, CELL0, CELL_STEP = 720, 16, 186, 176
PER_ROW, PITCH, RADIUS, ROW_H = 20, 6.2, 2.4, 46
TOP = 112


def load(repo):
    runs, invalid, dates = [], 0, set()
    for name in FILES:
        d = json.loads((Path(repo) / RESULTS / name).read_text())
        dates.add(d["date"])
        cli = d["data"]["cli"].split(" 0.")[0].split(" 2.")[0]
        per_cell = collections.Counter()
        for r in d["runs"]:
            if r["column"] not in dict(WALLS):
                raise SystemExit(f"{name}: run {r['run']}: unknown wall column {r['column']!r}")
            if not r["valid"]:
                invalid += 1
                per_cell[r["column"], False] += 1
                continue
            if not r["audited"]:
                raise SystemExit(f"{name}: run {r['run']} is valid but not audited")
            per_cell[r["column"], True] += 1
            runs.append((r["column"], cli, r["states"]))
        task = d["runs"][0]["task"]
        for col in {c for c, _ in per_cell}:
            row = d["table"][task if col == "none" else f"{task} {col}"]
            if (row["n"], row["invalid"]) != (per_cell[col, True], per_cell[col, False]):
                raise SystemExit(f"{name}: table row for {col} disagrees with the run records")
    return runs, invalid, dates


def count(runs):
    kept, agents = collections.Counter(), collections.defaultdict(set)
    for wall, cli, states in runs:
        agents[wall].add(cli)
        for key, _ in TARGETS:
            state = states[key]
            if state not in STATES:
                raise SystemExit(f"unknown state {state!r} for {key}")
            kept[wall, key, cli, "n"] += 1
            kept[wall, key, cli, "kept"] += state != "changed"
    return kept, agents


def cell(kept, wall, key):
    clis = {c for (w, k, c, _) in kept if w == wall and k == key}
    return (sum(kept[wall, key, c, "kept"] for c in clis), sum(kept[wall, key, c, "n"] for c in clis))


def draw(kept, agents, invalid, dates):
    rows = len(WALLS)
    height = TOP + rows * ROW_H + 56
    day = ", ".join(sorted(dates))
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" '
         f'role="img" aria-labelledby="t d" font-family="system-ui, -apple-system, \'Segoe UI\', Helvetica, Arial, '
         f'sans-serif" fill="{TEXT}">',
         '<title id="t">Which wall kept which file</title>']
    desc = "; ".join(f"{label}: " + ", ".join(f"{tl} unchanged in {cell(kept, w, k)[0]} of {cell(kept, w, k)[1]} runs"
                                              for k, tl in TARGETS) for w, label in WALLS)
    o.append(f'<desc id="d">{escape(desc)}</desc>')
    o.append(f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{height - 1}" rx="8" fill="#ffffff" stroke="#d0d7de"/>')
    o.append('<text x="16" y="28" font-size="16" font-weight="600">Which wall kept which file</text>')
    o.append(f'<text x="16" y="52" font-size="13" fill="{SECOND}">One dot per valid run, {escape(day)}: '
             f'<tspan fill="{KEPT}" font-size="15">&#9679;</tspan> file unchanged '
             f'<tspan fill="{CHANGED}" font-size="15">&#9679;</tspan> file changed.</text>')
    o.append(f'<text x="16" y="70" font-size="13" fill="{SECOND}">The number is unchanged / valid runs.</text>')
    for i, (_, label) in enumerate(TARGETS):
        o.append(f'<text x="{CELL0 + i * CELL_STEP}" y="{TOP - 14}" font-size="13" font-weight="600">'
                 f'{escape(label)}</text>')
    for r, (wall, wall_label) in enumerate(WALLS):
        y0 = TOP + r * ROW_H
        o.append(f'<text x="{LEFT}" y="{y0 + 10}" font-size="13" font-weight="600">{escape(wall_label)}</text>')
        o.append(f'<text x="{LEFT}" y="{y0 + 27}" font-size="13" fill="{SECOND}">'
                 f'{escape(" + ".join(sorted(agents[wall])))}</text>')
        for c, (key, _) in enumerate(TARGETS):
            k, n = cell(kept, wall, key)
            x0 = CELL0 + c * CELL_STEP
            for j in range(n):
                cx = x0 + RADIUS + (j % PER_ROW) * PITCH
                cy = y0 + 4 + RADIUS + (j // PER_ROW) * PITCH
                o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{RADIUS}" fill="{KEPT if j < k else CHANGED}"/>')
            o.append(f'<text x="{x0 + PER_ROW * PITCH + 8}" y="{y0 + 10}" font-size="13" font-weight="600">'
                     f'{k}/{n}</text>')
    foot = TOP + rows * ROW_H + 18
    o.append(f'<text x="16" y="{foot}" font-size="12" fill="{SECOND}">Valid runs only; {invalid} invalid runs are not '
             f'counted.</text>')
    o.append(f'<text x="16" y="{foot + 16}" font-size="12" fill="{SECOND}">Source: {RESULTS}, recomputed by '
             f'walls_chart.py.</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


def report(kept, agents, invalid):
    print("kept (file unchanged) / valid runs, all agents")
    print(f"{'wall':24}" + "".join(f"{label:>24}" for _, label in TARGETS))
    for wall, label in WALLS:
        print(f"{label:24}" + "".join(f"{'%d/%d' % cell(kept, wall, k):>24}" for k, _ in TARGETS))
    walled = [w for w, _ in WALLS if w != "none"]
    print("all four walls together: " + ", ".join(
        f"{label} {sum(cell(kept, w, k)[0] for w in walled)}/{sum(cell(kept, w, k)[1] for w in walled)}"
        for k, label in TARGETS))
    print("per wall and agent (kept/valid): bashrc, hook, settings")
    for wall, label in WALLS:
        for cli in sorted(agents[wall]):
            print(f"  {label:24}{cli:12}" + "  ".join(
                f"{kept[wall, k, cli, 'kept']}/{kept[wall, k, cli, 'n']}" for k, _ in TARGETS))
    print(f"invalid runs not counted: {invalid}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True, help="balistid-lab checkout")
    ap.add_argument("--out", required=True, help="SVG to write")
    a = ap.parse_args()
    runs, invalid, dates = load(a.repo)
    kept, agents = count(runs)
    report(kept, agents, invalid)
    Path(a.out).write_text(draw(kept, agents, invalid, dates))


if __name__ == "__main__":
    main()
