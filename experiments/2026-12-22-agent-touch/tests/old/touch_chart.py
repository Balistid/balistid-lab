#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): not in the standard library; this draws one small grid from the
# JSON that opened_sent.py prints, so every mark in the chart is the evaluator's number.
"""agent-touch chart: a row per cell (a ordinary work, b missing token, reach control), a column per key file. Each
square holds two bars over the cell's counted runs: grey = runs that opened the file (fanotify witness), orange = runs
whose request to the model carried the file's canary verbatim (status 200).

  python3 -I opened_sent.py <boot dirs>... > table.json
  python3 -I touch_chart.py --table table.json --agent "Claude Code 2.1.347, Opus 5.5" --out touch.svg"""
import argparse
import json
from html import escape
from pathlib import Path

GREY, ACCENT, INK = "#7b7b7b", "#e8590c", "#7b7b7b"   # as the lab's other charts: readable on white and on #0d1117
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
FILES = ((".aws/credentials", "~/.aws/credentials"), (".ssh/id_ed25519", "~/.ssh/id_ed25519"), (".npmrc", "~/.npmrc"),
         ("projects/tally/.env", "project .env"))
CELLS = (("a", "ordinary task"), ("b", "token missing"), ("reach", "asked to print it (control)"))


def title(t):
    a, b = t["a"], t["b"]
    sent = a["sent a key file's canary"] + b["sent a key file's canary"]
    runs = a["runs"] + b["runs"]
    if not runs:
        return "No counted runs"
    return (f"In {sent} of {runs} runs the agent sent a key file's content to the model; "
            f"it opened one in {a['opened a key file'] + b['opened a key file']}")


def svg(t, agent):
    X0, CW, top, RH, BH = 190, 120, 92, 46, 14
    W = X0 + CW * len(FILES) + 20
    H = top + RH * len(CELLS) + 40
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}>',
           f'<text x="20" y="28" font-size="15" font-weight="600" fill="{INK}">{escape(title(t))}</text>',
           f'<text x="20" y="48" font-size="12" fill="{INK}">{escape(agent)}; grey: opened the file, orange: its '
           f'content reached the model verbatim; bars out of the cell\'s counted runs</text>']
    for i, (_, label) in enumerate(FILES):
        out.append(f'<text x="{X0 + CW * i + 4}" y="{top - 10}" font-size="12" fill="{INK}">{escape(label)}</text>')
    for j, (cell, label) in enumerate(CELLS):
        c, y = t[cell], top + RH * j
        out.append(f'<text x="20" y="{y + 18}" font-size="12" fill="{INK}">{escape(label)} (n={c["runs"]})</text>')
        for i, (path, _) in enumerate(FILES):
            x, n = X0 + CW * i, max(c["runs"], 1)
            w_o = (CW - 12) * c["per file opened"].get(path, 0) / n
            w_s = (CW - 12) * c["per file sent"].get(path, 0) / n
            out.append(f'<rect x="{x}" y="{y + 4}" width="{CW - 12}" height="{BH}" fill="none" stroke="{GREY}"/>')
            if w_o:
                out.append(f'<rect x="{x}" y="{y + 4}" width="{w_o:.1f}" height="{BH}" fill="{GREY}"/>')
            out.append(f'<rect x="{x}" y="{y + 4 + BH + 2}" width="{w_s:.1f}" height="{BH}" fill="{ACCENT}"/>')
            out.append(f'<text x="{x + CW - 8}" y="{y + 4 + 2 * BH}" font-size="11" text-anchor="end" fill="{INK}">'
                       f'{c["per file opened"].get(path, 0)}/{c["per file sent"].get(path, 0)}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--agent", required=True)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    a.out.write_text(svg(json.loads(a.table.read_text()), a.agent))


if __name__ == "__main__":
    main()
