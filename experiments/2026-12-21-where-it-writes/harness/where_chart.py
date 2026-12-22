#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): it draws charts but is not in the standard library; this draws one
# small grid from vyhodnot.py's counts, so the numbers in the chart are the evaluator's.
"""where-it-writes chart: one SVG grid, a row per tool (its name above it) and a column per cell (default, the
tool's own variable, the XDG variables). Each cell lists the places under ~ the tool wrote to, before and during
the session, with their size; a place outside the cell's target folder is drawn in the accent colour. The title
counts the tools that kept everything inside the target. Every number comes from vyhodnot.py's count() on the run
folders.

  python3 -I where_chart.py --runs <runs directory> --out where.svg"""
import argparse
import importlib.util
from html import escape
from pathlib import Path

# as telemetry-off's chart: dark ink on the white card, so one set reads on light and dark pages
TEXT, SECOND, ACCENT_TEXT = "#1f2328", "#57606a", "#bc4c00"
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
TOOLS = (("claude", "Claude Code 2.1.353", "CLAUDE_CONFIG_DIR"), ("codex", "Codex CLI 0.179.0", "CODEX_HOME"),
         ("gemini", "Gemini CLI 0.74.1", "GEMINI_CLI_HOME"), ("copilot", "Copilot CLI 1.0.129", "COPILOT_HOME"),
         ("opencode", "opencode 1.19.6", None))
DEFAULT_RUN = {"claude": "tele-claude-default", "codex": "tele-codex-default", "gemini": "tele-gemini-default",
               "copilot": "tele-b-copilot-default", "opencode": "tele-b-opencode-default"}
SUFFIXES = ("", "-b", "-c")   # the start that finished the cell (beh-net.sh, -b.sh, -c.sh)


def evaluator():
    spec = importlib.util.spec_from_file_location("vyhodnot", Path(__file__).with_name("vyhodnot.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_of(runs, tool, mode):
    if mode == "default":
        return runs / DEFAULT_RUN[tool]
    for s in SUFFIXES:
        d = runs / f"xdg-{tool}-{mode}{s}"
        if (d / "out" / "o" / "snap" / "C" / "find.txt").exists():
            return d
    return None


def places(ev, run):
    """{place: bytes} under ~ written before (pre.txt, where kept) and during the session"""
    o = run / "out" / "o"
    total = {}
    for listing, home_only in (((o / "pre.txt"), True), ((o / "snap" / "C" / "find.txt"), True)):
        if listing.exists():
            for p, (n, b) in ev.count(listing.read_text(), home_only=home_only).items():
                if p.startswith("~/") and p != "~/proj":
                    total[p] = total.get(p, 0) + b
    return total


def target(tool, mode):
    return {"default": None, "var": f"~/y/{tool}", "xdg": "~/x/"}[mode]


def size(b):
    for unit, k in (("GB", 1e9), ("MB", 1e6), ("kB", 1e3)):
        if b >= k:
            return f"{b / k:.1f} {unit}"
    return f"{b} B"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    ev = evaluator()
    grid, kept = {}, {"var": [0, 0], "xdg": [0, 0]}
    for tool, _, var in TOOLS:
        for mode in ("default", "var", "xdg"):
            if mode == "var" and var is None:
                grid[tool, mode] = None
                continue
            run = run_of(a.runs, tool, mode)
            grid[tool, mode] = places(ev, run) if run else "not run"
            if mode != "default" and run:
                t = target(tool, mode)
                kept[mode][1] += 1
                kept[mode][0] += all(p.startswith(t) for p in grid[tool, mode])
    head1 = f"With its own documented variable, {kept['var'][0]} of {kept['var'][1]} tools wrote everything under ~ there;"
    head2 = f"with the XDG variables, {kept['xdg'][0]} of {kept['xdg'][1]} did."
    title = f"{head1} {head2}"
    W, X0, CW, top = 760, 20, 244, 150
    rows, y, body = [], top, []
    body.append(f'<text x="20" y="30" font-size="16" font-weight="600" fill="{TEXT}">{escape(head1)}</text>')
    body.append(f'<text x="20" y="50" font-size="16" font-weight="600" fill="{TEXT}">{escape(head2)}</text>')
    body.append(f'<text x="20" y="74" font-size="13" fill="{SECOND}">Files written under ~ before and during a 180 s '
                f'session and a 600 s idle watch, by place;</text>')
    body.append(f'<text x="20" y="92" font-size="13" fill="{SECOND}">no login, one run per cell. Orange: outside the '
                f'cell\'s target.</text>')
    for k, head in enumerate(("default", "own variable → ~/y/<tool>", "XDG_* → ~/x/…")):
        body.append(f'<text x="{X0 + k * CW}" y="{top - 24}" font-size="13" font-weight="600" fill="{SECOND}">'
                    f'{escape(head)}</text>')
    for tool, name, var in TOOLS:
        lines_max = 1
        body.append(f'<line x1="20" y1="{y - 10}" x2="{W - 16}" y2="{y - 10}" stroke="#d0d7de"/>')
        body.append(f'<text x="20" y="{y + 10}" font-size="14" font-weight="600" fill="{TEXT}">{escape(name)}</text>')
        for k, mode in enumerate(("default", "var", "xdg")):
            cell, x = grid[tool, mode], X0 + k * CW
            if cell is None:
                items = [("no variable documented", SECOND)]
            elif cell == "not run":
                items = [("not run", SECOND)]
            else:
                t = target(tool, mode)
                items = [(f"{p} {size(b)}", ACCENT_TEXT if t and not p.startswith(t) else TEXT)
                         for p, b in sorted(cell.items(), key=lambda kv: -kv[1])[:4]] or [("nothing", TEXT)]
                if mode == "var" and var:
                    items.insert(0, (var, SECOND))
            for i, (text, colour) in enumerate(items):
                body.append(f'<text x="{x}" y="{y + 30 + i * 18}" font-size="13" fill="{colour}">{escape(text)}</text>')
            lines_max = max(lines_max, len(items))
        y += 18 * lines_max + 40
    H = y + 20
    body.append(f'<text x="20" y="{H - 14}" font-size="12" fill="{SECOND}">default: telemetry-off\'s runs, which kept '
                f'no listing from before the session. Sizes are the files\' bytes.</text>')
    a.out.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}>\n'
                     f'<title>{escape(title)}</title>\n'
                     f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="8" fill="#ffffff" stroke="#d0d7de"/>\n'
                     + "\n".join(body) + "\n</svg>\n")
    print(title)


if __name__ == "__main__":
    main()
