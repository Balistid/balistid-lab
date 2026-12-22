#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): it draws charts but is not in the standard library; this draws
# one small bar chart from score/table.py's own reading of the runs, so the numbers in the chart are the evaluator's.
"""autofetch chart: one row per tool that was one version behind, the megabytes it received in the first 180 s session
of the first run (closed connections in the proxy's log), and whether a newer version of it ran at the restart.

  python3 -I fetch_chart.py --out fetch.svg"""
import argparse
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "score"))
import table   # noqa: E402

# as telemetry-off's chart: dark ink on the white card, so one set reads on light and dark pages
TEXT, SECOND, MARK = "#1f2328", "#57606a", "#6e7781"
ACCENT, ACCENT_TEXT = "#e8590c", "#bc4c00"
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
ROWS = (("copilot:previous", "Copilot CLI"), ("gemini:previous", "Gemini CLI"), ("opencode:previous", "opencode"),
        ("codex:previous", "Codex CLI"), ("claude:previous", "Claude Code (npm)"),
        ("claude:previous-native", "Claude Code (native)"))


def reading(cell):
    """(start version, MB down in the first session, [version at the restart of each run])"""
    prefixes = ("af-", "af-r2-", "af-r3-") if cell in table.REPEATED else ("af-",)
    runs = [table.load([cell], p)[cell] for p in prefixes]
    return runs[0]["cell"]["version"], runs[0]["net"]["session"][2] / 1e6, [r["versions"]["restart"] for r in runs]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    rows = [(name, *reading(cell)) for cell, name in ROWS]
    updated = [name for name, v0, _, after in rows if set(after) != {v0}]
    title = f"{' and '.join(updated)} updated themselves at a signed-out first screen"
    W, X0, top, RH = 760, 232, 98, 32
    scale = 200 / max(r[2] for r in rows)
    body = [f'<text x="20" y="30" font-size="16" font-weight="600" fill="{TEXT}">{escape(title)}</text>',
            f'<text x="20" y="54" font-size="13" fill="{SECOND}">Megabytes received in the first 180 s, first run, each '
            f'tool on an older version;</text>',
            f'<text x="20" y="72" font-size="13" fill="{SECOND}">orange: a newer version ran at the next start.</text>']
    for i, (name, v0, mb, after) in enumerate(rows):
        y, n = top + i * RH, sum(v != v0 for v in after)
        colour, ink = (ACCENT, ACCENT_TEXT) if n else (MARK, TEXT)
        runs = f"{n} of {len(after)} runs" if len(after) > 1 else "1 run"
        what = f"updated to {after[-1]}, {runs}" if n else f"no update, {runs}"
        body += [f'<text x="20" y="{y + 14}" font-size="13" font-weight="600" fill="{TEXT}">{escape(f"{name} {v0}")}</text>',
                 f'<rect x="{X0}" y="{y + 2}" width="{max(mb * scale, 1):.1f}" height="14" fill="{colour}"/>',
                 f'<text x="{X0 + max(mb * scale, 1) + 8:.1f}" y="{y + 14}" font-size="13" fill="{ink}">'
                 f'{mb:.1f} MB, {escape(what)}</text>']
    H = top + len(rows) * RH + 30
    body.append(f'<text x="20" y="{H - 14}" font-size="12" fill="{SECOND}">Codex CLI fetched plugins and opencode npm '
                f'packages, not a newer version of themselves.</text>')
    a.out.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}>\n'
                     f'<title>{escape(title)}</title>\n'
                     f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="8" fill="#ffffff" stroke="#d0d7de"/>\n'
                     + "\n".join(body) + "\n</svg>\n")
    print(title)


if __name__ == "__main__":
    main()
