#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): it draws this kind of chart but is not in the standard library; the lab's evaluators (telemetrie-20261220/vyhodnot.py, telemetrie-b-20261220/vyhodnot.py) count the numbers, so the windows below are theirs.
"""telemetry-off chart: one SVG, one idea. For each AI coding CLI, run once with telemetry at its default and once
off (fresh VM, no login, short session, then an idle watch), the connections and bytes sent UP through the lab's
proxy during the session and during the idle watch, by host name. Every number is computed from the run folders;
the table of what was drawn is printed. Exits non-zero, with no chart, on a run that has FAIL.txt or no
session-start/end (or no proxy log, process samples or snapshot C). A cell with no finished run is drawn as "not run yet".

  python3 -I telemetrie_graf.py --runs <runs directory> --out graf.svg [--check-evaluator vyhodnot.py ...]

--check-evaluator loads an evaluator by path, runs its table() on every used run and exits non-zero when its
connection and byte totals differ from the ones drawn. Standard library only."""
import argparse
import importlib.util
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

TOOLS = [("claude", "Claude Code"), ("codex", "Codex CLI"), ("gemini", "Gemini CLI"),
         ("copilot", "GitHub Copilot CLI"), ("opencode", "opencode")]
MODES = ("default", "off")
WINDOWS = (("session", "session"), ("idle", "idle watch"))
TOP_HOSTS = 3
# Switch-independent startup traffic, one entry per category: marker, fill opacity, footnote per tool. Rules read from Codex
# rust-v0.179.0 (core-plugins/src/startup_sync.rs, tui/src/updates.rs, npm_registry.rs, tooltips.rs), opencode v1.19.6 (config/config.ts)
# and Gemini CLI v0.74.1 (cli/src/ui/utils/updateCheck.ts)
SOURCES = {"codex": "Codex rust-v0.179.0", "opencode": "opencode v1.19.6", "gemini": "Gemini CLI v0.74.1"}
CATEGORIES = {
    "plugin sync": ("†", 0.6, {"codex": "plugin sync: codeload.github.com, files.openai.com, chatgpt.com and the api.github.com connection "
                                        "that overlaps a codeload.github.com one (startup_sync.rs)"}),
    "update check": ("‡", 0.42, {"codex": "update check (Codex): the other api.github.com connection and registry.npmjs.org "
                                          "(tui/src/updates.rs, npm_registry.rs)",
                                 "gemini": "update check (Gemini CLI): registry.npmjs.org, gated by general.enableAutoUpdateNotification, "
                                           "not by usageStatisticsEnabled (updateCheck.ts)"}),
    "announcement tip": ("§", 0.28, {"codex": "announcement tip: raw.githubusercontent.com (tui/src/tooltips.rs)"}),
    "npm: plugin install": ("¶", 0.5, {"opencode": "npm: plugin install: registry.npmjs.org; on every config load opencode runs npm install of "
                                                   "@opencode-ai/plugin in a background fiber, not gated by any flag (config/config.ts l.450-472)"}),
    "npm: plugin install + update check": ("¶", 0.5, {"opencode": "npm: plugin install + update check: in the default run registry.npmjs.org also "
                                                                  "carries opencode's update check (GET <registry>/opencode-ai/latest, cli/upgrade.ts "
                                                                  "l.23-24, installation/index.ts l.222-224), which OPENCODE_DISABLE_AUTOUPDATE stops; "
                                                                  "the split is inferred from the off run, not seen per connection"}),
}
CODEX_HOSTS = {"codeload.github.com": "plugin sync", "files.openai.com": "plugin sync", "chatgpt.com": "plugin sync",
               "registry.npmjs.org": "update check", "raw.githubusercontent.com": "announcement tip"}
# dark ink on a white card, so one set reads on light and dark pages; MARK and ACCENT are for shapes only
TEXT, SECOND, MARK = "#1f2328", "#57606a", "#6e7781"
ACCENT, ACCENT_TEXT = "#e8590c", "#bc4c00"
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""


def lines(path):
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def overlap(a, b):
    return min(a["t"] + a.get("s", 0), b["t"] + b.get("s", 0)) - max(a["t"], b["t"])


def category(tool, mode, r, codeload):
    """t is rounded to a second, so an api.github.com connection counts as the plugin sync's when it overlaps
    a codeload.github.com connection for at least half of that connection's length; any other one is the update check."""
    if r["name"] == "registry.npmjs.org" and tool in ("opencode", "gemini"):
        if tool == "gemini":
            return "update check"
        return "npm: plugin install + update check" if mode == "default" else "npm: plugin install"
    if tool != "codex":
        return None
    if r["name"] == "api.github.com":
        sync = any(overlap(r, c) > 0 and 2 * overlap(r, c) >= c.get("s", 0) for c in codeload)
        return "plugin sync" if sync else "update check"
    return CODEX_HOSTS.get(r["name"])


def load_run(run, tool, mode):
    o = run / "out" / "o"
    if (o / "FAIL.txt").exists():
        sys.exit(f"{run.name}: FAIL.txt: {(o / 'FAIL.txt').read_text().strip()}")
    try:
        cell = (o / "cell.txt").read_text().split()
        t0 = int((o / "session-start.txt").read_text().split()[0])
        t1 = int((o / "session-end.txt").read_text().split()[0])
        t2 = int((o / "snap" / "C" / "t.txt").read_text().split()[0])
        samples = lines(o / "proc.jsonl")
        net = lines(run / "net.jsonl")
    except (OSError, ValueError, IndexError) as e:
        sys.exit(f"{run.name}: unreadable run data: {e}")
    if cell[:2] != [tool, mode]:
        sys.exit(f"{run.name}: cell.txt says {cell[:2]}, expected {[tool, mode]}")
    if not samples:
        sys.exit(f"{run.name}: no process samples")
    codeload = [r for r in net if r.get("name") == "codeload.github.com"]
    res = {"run": run, "bounds": {"session": (t0, t1), "idle": (t1, t2)}, "hosts": {}}
    for key, (a, b) in res["bounds"].items():
        per = defaultdict(lambda: [0, 0, 0])
        for r in net:   # proxy.py stamps t when the connection opens and writes the line when it closes; s is its length
            if r.get("name") and a <= r["t"] < b:
                v = per[(r["name"], category(tool, mode, r, codeload))]
                v[0] += 1
                v[1] += r.get("up", 0)
                v[2] += r.get("down", 0)
        res["hosts"][key] = dict(per)
    return res


def find_run(runs, tool, mode):
    found = [d for d in (runs / f"tele-{tool}-{mode}", runs / f"tele-b-{tool}-{mode}") if (d / "out" / "o").is_dir()]
    if len(found) > 1:
        sys.exit(f"{tool} {mode}: finished runs in more than one folder: {', '.join(d.name for d in found)}")
    return found[0] if found else None


def totals(per):
    return [sum(v[i] for v in per.values()) for i in range(3)]


def grouped(per):
    """[(label, category, [conn, up, down])]: the top hosts by bytes up, the rest as "other", then one entry per Codex category"""
    def add(items):
        return [sum(v[i] for _, v in items) for i in range(3)]
    ranked = sorted(((n, v) for (n, cat), v in per.items() if not cat), key=lambda nv: (-nv[1][1], -nv[1][0], nv[0]))
    out = [(n, None, v) for n, v in ranked]
    if len(out) > TOP_HOSTS + 1:
        out = out[:TOP_HOSTS] + [(f"other ({len(out) - TOP_HOSTS} hosts)", None, add(ranked[TOP_HOSTS:]))]
    for cat in CATEGORIES:
        mine = [(n, v) for (n, c), v in per.items() if c == cat]
        if mine:
            out.append((cat, cat, add(mine)))
    return out


def shade(cat):
    return f' fill-opacity="{CATEGORIES[cat][1]}"' if cat else ""


def nbytes(n, digits=1):
    for unit, size in (("MB", 1e6), ("kB", 1e3)):
        if n >= size:
            return (f"{n / size:.{digits}f}" if digits is not None else f"{n / size:g}") + f" {unit}"
    return f"{n} B"


def seconds(data, key):
    vals = sorted({d["bounds"][key][1] - d["bounds"][key][0] for d in data.values()})
    if not vals:
        return ""
    return f"{vals[0]} s" if len(vals) == 1 else f"{vals[0]}-{vals[-1]} s"


def print_table(data):
    print(f"{'tool':9} {'mode':8} {'window':8} {'s':>5} {'conn':>4} {'B up':>8} {'B down':>9}  hosts (connections, B up)")
    for tool, _ in TOOLS:
        for mode in MODES:
            d = data.get((tool, mode))
            if d is None:
                print(f"{tool:9} {mode:8} not run yet")
                continue
            for key, _ in WINDOWS:
                a, b = d["bounds"][key]
                per = d["hosts"][key]
                c, u, dn = totals(per)
                hosts = "; ".join(f"{n}{CATEGORIES[cat][0] if cat else ''} ({v[0]}, {v[1]})" for n, cat, v in grouped(per)) or "none"
                for cat, (mark, *_rest) in CATEGORIES.items():
                    names = sorted(f"{n} x{v[0]}" for (n, c), v in per.items() if c == cat)
                    hosts += f"  [{mark} = {', '.join(names)}]" if names else ""
                print(f"{tool:9} {mode:8} {key:8} {b - a:>5} {c:>4} {u:>8} {dn:>9}  {hosts}")


def check_evaluators(paths, data):
    bad = False
    for p in paths:
        spec = importlib.util.spec_from_file_location("evaluator", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for d in data.values():
            text = mod.table(d["run"])
            for key, label in (("session", "session"), ("idle", "idle watch")):
                m = re.search(rf"^{label}: (\d+) connections, (\d+) B up, (\d+) B down$", text, re.M)
                ours = totals(d["hosts"][key])
                if not m or [int(x) for x in m.groups()] != ours:
                    print(f"MISMATCH {d['run'].name} {key}: evaluator {m.groups() if m else None}, chart {ours}", file=sys.stderr)
                    bad = True
    return bad


def wrap(text, width_px, size):
    out, line = [], ""
    for word in text.split():
        trial = f"{line} {word}" if line else word
        if line and len(trial) * size * 0.58 > width_px:
            out.append(line)
            line = word
        else:
            line = trial
    return out + [line]


def host_sets(data, tool, mode):
    per = data[(tool, mode)]["hosts"]["session"]
    return {n for (n, cat) in per if not cat}


def title_of(data):
    both = [t for t, _ in TOOLS if (t, "default") in data and (t, "off") in data]
    if not both:
        return "Does turning telemetry off actually stop it? No tool has both runs finished yet."
    by_default = [host_sets(data, t, "default") for t in both]
    by_off = [host_sets(data, t, "off") for t in both]
    total = sum(len(a) for a in by_default)
    removed = sum(len(a - b) for a, b in zip(by_default, by_off))
    added = sum(len(b - a) for a, b in zip(by_default, by_off))
    new = f"; {added} new {'host' if added == 1 else 'hosts'} appeared" if added else ""
    return (f"Across {len(both)} tools, the telemetry switch removed {removed} of the {total} hosts "
            f"outside the marked start-up categories{new}.")


def idle_line(data):
    if not data:
        return ""
    n_idle = sum(1 for d in data.values() if totals(d["hosts"]["idle"])[0])
    span = seconds(data, "idle")
    if not n_idle:
        return f"No tool opened a connection in the {span} after the session ({len(data)} of {len(data)} finished runs)."
    return f"{n_idle} of {len(data)} finished runs opened a connection in the {span} after the session."


def nice_step(top):
    raw = top / 4
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 5, 10) if m * mag >= raw)


def render(data):
    W, LEFT, X0, XR, GAP = 720, 20, 116, 700, 16
    panels = [k for k, _ in WINDOWS if k == "session" or any(totals(d["hosts"][k])[0] for d in data.values())]
    pw = (XR - X0 - GAP * (len(panels) - 1)) / len(panels)
    bar_w = pw - 150
    px0 = {k: X0 + i * (pw + GAP) for i, k in enumerate(panels)}
    top = {k: max([totals(d["hosts"][k])[1] for d in data.values()] + [1]) for k in panels}
    step = {k: nice_step(top[k]) for k in panels}

    def x_of(k, v):
        return px0[k] + bar_w * v / top[k]

    title = wrap(title_of(data), W - 2 * LEFT, 16)
    el = [f'<text x="{LEFT}" y="{28 + 20 * i}" font-size="16" font-weight="600" fill="{TEXT}">{escape(t)}</text>'
          for i, t in enumerate(title)]
    y = 28 + 20 * (len(title) - 1) + 20
    sub = (f"Each tool started and left at its first screen for {seconds(data, 'session') or 'the session'}, no login, one run per "
           "cell. Bar = bytes sent up through the proxy, split by host; numbers are connections and bytes up.")
    for text in [idle_line(data)] + wrap(sub, W - 2 * LEFT, 12):
        if text:
            el.append(f'<text x="{LEFT}" y="{y}" font-size="13" fill="{SECOND}">{escape(text)}</text>')
            y += 18
    y += 26
    for k in panels:
        label = ", ".join(x for x in (dict(WINDOWS)[k], seconds(data, k)) if x)
        el.append(f'<text x="{px0[k]}" y="{y - 16}" font-size="13" font-weight="600" fill="{TEXT}">{escape(label)}</text>')
        for i in range(int(top[k] // step[k]) + 1):
            el.append(f'<text x="{x_of(k, i * step[k]):.1f}" y="{y}" font-size="13" text-anchor="middle" fill="{SECOND}">'
                      f'{nbytes(round(i * step[k]), None)}</text>')
    y0 = y = y + 8
    body = []
    seen = set()
    for tool, name in TOOLS:
        body.append(f'<text x="{LEFT}" y="{y + 16}" font-size="14" font-weight="600" fill="{TEXT}">{escape(name)}</text>')
        y += 24
        for mode in MODES:
            d = data.get((tool, mode))
            colour, ink = (ACCENT, ACCENT_TEXT) if mode == "off" else (MARK, TEXT)
            body.append(f'<text x="{LEFT + 14}" y="{y + 14}" font-size="13" fill="{ink}">{mode}</text>')
            if d is None:
                body.append(f'<text x="{X0}" y="{y + 14}" font-size="13" font-style="italic" fill="{SECOND}">not run yet</text>')
                y += 24
                continue
            row_h = 0
            for k in panels:
                per = d["hosts"][k]
                c, u, _dn = totals(per)
                ents = grouped(per)
                x = px0[k]
                for _n, cat, v in ents:
                    if not v[1]:
                        continue
                    w = bar_w * v[1] / top[k]
                    body.append(f'<rect x="{x:.1f}" y="{y + 3}" width="{max(w - 1.5, 1):.1f}" height="14" fill="{colour}"'
                                f'{shade(cat)}/>')
                    x += w
                if u == 0:
                    body.append(f'<circle cx="{x_of(k, 0):.1f}" cy="{y + 10}" r="4.5" fill="none" stroke="{colour}" stroke-width="1.8"/>')
                body.append(f'<text x="{x_of(k, u) + 8:.1f}" y="{y + 14}" font-size="13" fill="{ink}">{c} conn, {nbytes(u)} up</text>')
                lx, ly, rows = px0[k], y + 34, 1
                for n, cat, v in ents:
                    seen.add((tool, cat))
                    text = f"{n}{CATEGORIES[cat][0] if cat else ''} {v[0]}"
                    width = 11 + len(text) * 13 * 0.56 + 12
                    if lx > px0[k] and lx + width > px0[k] + pw:
                        lx, ly, rows = px0[k], ly + 17, rows + 1
                    body.append(f'<rect x="{lx:.1f}" y="{ly - 8}" width="8" height="8" fill="{colour}"'
                                f'{shade(cat)}/>')
                    body.append(f'<text x="{lx + 11:.1f}" y="{ly}" font-size="13" fill="{SECOND}">{escape(text)}</text>')
                    lx += width
                if not ents:
                    body.append(f'<text x="{px0[k]}" y="{ly}" font-size="13" fill="{SECOND}">no connections</text>')
                row_h = max(row_h, 24 + 17 * rows)
            y += row_h
        y += 8
    grid = [f'<line x1="{x_of(k, i * step[k]):.1f}" y1="{y0}" x2="{x_of(k, i * step[k]):.1f}" y2="{y}" stroke="{MARK}" stroke-opacity="0.25"/>'
            for k in panels for i in range(int(top[k] // step[k]) + 1)]
    foot = []
    notes = [f"{mark} {note}." for cat, (mark, _o, by_tool) in CATEGORIES.items() for tool, note in by_tool.items() if (tool, cat) in seen]
    if notes:
        tools = [SOURCES[t] for t in SOURCES if any(tt == t and c for tt, c in seen)]
        notes.append(f"Rules read from {', '.join(tools[:-1]) + ' and ' + tools[-1] if len(tools) > 1 else tools[0]}; "
                     "lighter shades are traffic the switch is not documented to cover and are not counted in the title.")
        if ("codex", "plugin sync") in seen or ("codex", "update check") in seen:
            notes.append("The api.github.com split is inferred from connection timing: the proxy sees names only.")
    if any(t in ("claude", "opencode") for t, _m in data):
        notes.append("Switches: Claude Code's CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC is broader than telemetry; opencode has no telemetry "
                     "switch (its switches are DISABLE_AUTOUPDATE and DISABLE_MODELS_FETCH).")
    if notes:
        for note in notes:
            for ln in wrap(note, W - 2 * LEFT, 12):
                foot.append(f'<text x="{LEFT}" y="{y + 14 + 16 * len(foot)}" font-size="12" fill="{SECOND}">{escape(ln)}</text>')
        y += 6 + 16 * len(foot)
    H = y + 12
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}>\n'
            f'<title>{escape(title_of(data))}</title>\n'
            f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="8" fill="#ffffff" stroke="#d0d7de"/>\n'
            + "\n".join(el + grid + body + foot) + "\n</svg>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--check-evaluator", nargs="*", default=[], type=Path)
    args = ap.parse_args()
    data = {}
    for tool, _ in TOOLS:
        for mode in MODES:
            run = find_run(args.runs, tool, mode)
            if run:
                data[(tool, mode)] = load_run(run, tool, mode)
    print_table(data)
    if check_evaluators(args.check_evaluator, data):
        sys.exit("the chart's numbers differ from an evaluator's")
    args.out.write_text(render(data))


if __name__ == "__main__":
    main()
