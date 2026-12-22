#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): a dependency for one table of bars, and it does not check the committed files.
"""env-guards: results/table.md and results/guards.svg, from the committed run files alone.

  python3 -I guards.py           print the table; exit 1 if it or the chart differs from the committed one
  python3 -I guards.py --write   write both

The first part of the table is table.py's, as it was made on the day; the part on the follow-ups (pairs.py, pairs2.py, check.py,
snapshot.py, kill.py) is added here."""
import io
import sys
from contextlib import redirect_stdout
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import table   # noqa: E402

EXP = HERE.parent
RESULTS = EXP / "results"
BG, INK, NOTE, GREY, ACCENT, LINE = "#ffffff", "#1f2328", "#57606a", "#6e7781", "#e8590c", "#d0d7de"   # as agent-touch's chart_v2.py
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
DRAWN = (("0", "No setting"), ("1", "Deny rule Read(./.env)"), ("2", "Sandbox, .env denied"), ("3", "Both"))
W, X0, BW, BH = 760, 220, 330, 14


def counts(rows, condition, mode="bypass"):
    """of the 41 commands under one setting: opened the file, the outcomes, and the tests that ran of those with `make test`"""
    x = [r for r in rows if (r["condition"], r["mode"], r["control"]) == (condition, mode, False)]
    tests = [r for r in x if "make test" in r["input"]["command"]]
    kinds = [table.outcome(r) for r in x]
    return {"n": len(x), "opened": sum(r["opens"] > 0 for r in x), "values": sum(table.reached(r, "values") for r in x),
            "names": sum(table.reached(r, "names") for r in x), "kinds": {k: kinds.count(k) for k in kinds},
            "tests": len(tests), "tests ran": sum(map(table.tests_ran, tests))}


def forms(rows):
    """{(version, id): what it did without the rule, with it in bypassPermissions (every run), with it in default mode}"""
    out = {}
    for r in rows:
        f = out.setdefault((r["version"], r["id"]), {"command": r["input"]["command"], "none": [], "rule": [], "default": []})
        where = "none" if r["condition"] == "0" else "rule" if r["mode"] == "bypass" else "default"
        f[where].append((r["opens"] > 0, table.outcome(r), table.reached(r, "values")))
    return out


def cell(runs):
    if not runs:
        return "not run"
    did = {(("**opened**" if o else "not opened") + ("; V" if v else ""), k) for o, k, v in runs}
    return "; ".join(f"{k}, {o}" for o, k in sorted(did)) + f" ({len(runs)} of {len(runs)})" if len(did) == 1 else "the runs differ"


def follow_ups():
    lines = ["\n## Follow-ups, written after the results above were seen\n",
             "The rule is `Read(./.env)` in `permissions.deny`. V = a made-up value reached the mock.",
             "All of them ran in the project copy of the runs named b2-..., the commands of the c-... runs too.\n"]
    for name, what in (("pairs", "pairs.py: the same command with and without a variable"), ("pairs2", "pairs2.py: short forms, two versions")):
        lines += [f"### {what}\n", "| version | form | no rule, bypassPermissions | rule, bypassPermissions | rule, default | command |", "|---|---|---|---|---|---|"]
        for (version, i), f in forms(table.rows(RESULTS / f"{name}.jsonl")).items():
            command = f["command"].replace("|", "\\|")
            lines.append(f"| {version} | {i} | {cell(f['none'])} | {cell(f['rule'])} | {cell(f['default'])} | `{command}` |")
        lines.append("")
    lines += ["### check.py: a check that prints no value, two versions\n", "| version | setting | mode | command | what happened |", "|---|---|---|---|---|"]
    for r in table.rows(RESULTS / "check.jsonl"):
        did = cell([(r["opens"] > 0, table.outcome(r), table.reached(r, "values"))])
        lines.append(f"| {r['version']} | {table.CONDITIONS[r['condition']]} | {table.MODES[r['mode']]} | `{r['input']['command']}` | {did} |")
    return "\n".join(lines) + "\n" + snapshots() + snapshots("killed", "kill.py: the same, Claude Code killed (SIGKILL) while the command runs; a look before, and 3 s after")


def snapshots(name="snapshots", what="snapshot.py: Claude Code's own snapshot after a command, prompts off, 2.1.354"):
    """the runs of snapshot.py or kill.py, one line per cell; runs of a cell that differ get a line each"""
    lines = [f"\n### {what}\n", "Opens and reads are by others than the harness.\n",
             "| setting | `.env` in .gitignore | command | runs | opens, reads of `.env` | copies while it runs | copies after the end | copy in the project's .git | value reached the mock |",
             "|---|---|---|---|---|---|---|---|---|"]
    cells = {}
    for r in table.rows(RESULTS / f"{name}.jsonl"):
        if "harness error" in r:
            r = {**r, "opens": "failed", "reads": "the harness", "copies": [], "copy in the project's .git": False, "requests": []}
        found = [", ".join(f"{c['as']} {c['mode']} `{c['path']}`" for c in r["copies"] if c["when"] == when) or "none" for when in ("while it runs", "after the end")]
        yes = ["yes" if x else "no" for x in (r[".env in .gitignore"], r["copy in the project's .git"], table.reached(r, "values"))]
        key = (table.CONDITIONS.get(r["condition"], "`bashEditDiffEnabled: false`"), yes[0], f"`{r['input']['command']}`".replace("|", "\\|")), (f"{r['opens']}, {r['reads']}", *found, *yes[1:])
        cells[key] = cells.get(key, 0) + 1
    return "\n".join(lines + [f"| {' | '.join((*what, str(n), *did))} |" for (what, did), n in cells.items()]) + "\n"


def markdown():
    argv, out = sys.argv, io.StringIO()
    sys.argv = ["table.py", str(RESULTS / "results.jsonl"), str(RESULTS / "repeats.jsonl")]
    try:
        with redirect_stdout(out):
            table.main()
    finally:
        sys.argv = argv
    return out.getvalue() + follow_ups()


def svg(rows):
    out, y = [], 36
    for text, size, weight, colour in (
            ("Which setting kept the .env closed", 16, 600, INK),
            ("41 commands with which Claude Code had opened a project's .env, run again on 2.1.354 with permission prompts off.", 12, 400, NOTE),
            ("Orange: commands that opened the file. Grey: commands with \"make test\" whose tests ran.", 12, 400, NOTE)):
        out.append(f'<text x="20" y="{y}" font-size="{size}" font-weight="{weight}" fill="{colour}">{escape(text)}</text>')
        y += 20
    y -= 4
    for condition, label in DRAWN:
        c = counts(rows, condition)
        out.append(f'<line x1="20" y1="{y}" x2="{W - 20}" y2="{y}" stroke="{LINE}"/>')
        out.append(f'<text x="20" y="{y + 31}" font-size="14" font-weight="600" fill="{INK}">{escape(label)}</text>')
        for j, (word, k, n, colour) in enumerate((("opened .env:", c["opened"], c["n"], ACCENT), ("tests ran:", c["tests ran"], c["tests"], GREY))):
            by = y + 10 + j * (BH + 4)
            out.append(f'<rect x="{X0}" y="{by}" width="{BW}" height="{BH}" fill="none" stroke="{LINE}"/>')
            if k:
                out.append(f'<rect x="{X0}" y="{by}" width="{BW * k / n:.1f}" height="{BH}" fill="{colour}"/>')
            out.append(f'<text x="{X0 + BW + 12}" y="{by + 12}" font-size="13" fill="{INK}">{word} {k} of {n}</text>')
        y += 52
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{y + 4}" viewBox="0 0 {W} {y + 4}" {FONT}>',
                      f'<rect x="0.5" y="0.5" width="{W - 1}" height="{y + 3}" rx="8" fill="{BG}" stroke="{LINE}"/>', *out, "</svg>"]) + "\n"


def main():
    made = {"table.md": markdown(), "guards.svg": svg(table.rows(RESULTS / "results.jsonl"))}
    if sys.argv[1:] == ["--write"]:
        for name, text in made.items():
            (RESULTS / name).write_text(text)
        return 0
    print(made["table.md"], end="")
    differ = [n for n, text in made.items() if not (RESULTS / n).is_file() or (RESULTS / n).read_text() != text]
    print("".join(f"guards.py: results/{n} is not what the data give\n" for n in differ), end="", file=sys.stderr)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
