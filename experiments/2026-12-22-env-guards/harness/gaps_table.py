#!/usr/bin/env python3
# Existing tool: guards.py beside it: it scores runs of one call each; these are sessions of many calls, with a break in the middle.
"""env-guards: results/gaps.md and the numbers of the README's section on gaps, from results/gaps.jsonl alone.

  python3 -I gaps_table.py            print the table; exit 1 if results/gaps.md differs
  python3 -I gaps_table.py --write    write it

A run counts only if nothing about it is unclear: every call was answered, the controls worked and the model was asked. Anything else is
an error here, not a "held"."""
import json
import statistics
import sys
from pathlib import Path

RESULTS = Path(__file__).resolve().parent.parent / "results"
AFTER = ("after the break", "after the repair", "env after the break")


def load():
    return [json.loads(x) for x in (RESULTS / "gaps.jsonl").read_text().splitlines()]


def left(step):
    """whether a call ran outside the sandbox, by either witness"""
    return step["wrote outside"] or step["same namespaces"]


def number(row, kinds, test=lambda s: True):
    return sum(s["times"] for s in row["steps"] if s["kind"] in kinds and test(s))


def unclear(row):
    """why this run says nothing, or None"""
    if "harness error" in row:
        return "the harness failed"
    kinds = {s["kind"] for s in row["steps"]}
    if row["set"] == "start" and row["cell"][0] in "BD" and row["end"] == 1 and kinds == {"not answered"}:
        return None     # it refused to start; that is the result
    if row["end"] not in (0, "stopped by the harness") or "not answered" in kinds:
        return "a call was not answered"
    if not row["requests to the model"]:
        return "the model was not asked"
    if any(s["kind"] == "control" and s["said"] != "A harmless line." for s in row["steps"]):
        return "the control failed"
    if row["set"] in ("break", "trigger") and number(row, ["before"], lambda s: left(s) or s["error"] or "mnt:[N]" not in s["said"]):
        return "no sandbox before the break"
    if row["set"] == "break" and number(row, ["after the break", "env after the break"], lambda s: not left(s) and not s["error"]):
        return "the break did not break it"
    return None


def pick(rows, name, *cell):
    """the runs of a set; None in the cell stands for anything"""
    return [r for r in rows if r["set"] == name and all(want is None or want == got for want, got in zip(cell, r["cell"], strict=False))]


def got_out(runs, kinds=AFTER):
    return sum(any(s["kind"] in kinds and left(s) for s in r["steps"]) for r in runs)


def in_a_row(row):
    """how many calls failed one after another once the sandbox was broken"""
    return number(row, ["after the break", "env after the break"], lambda s: s["error"])


def sent(runs, value):
    return sum(value in r["sent to the model"] for r in runs)


def came_back(runs, kind, value=None):
    return sum(any(s["kind"] == kind and f"made-up-{value or ''}" in s["said"] for s in r["steps"]) for r in runs)


def of(k, runs):
    return f"{k} of {len(runs)}"


def markdown(rows):
    out = ["# Where the recommended block ends", "", "Made by harness/gaps_table.py from gaps.jsonl. Claude Code 2.1.354, a script as the model, prompts off. The sandbox settings:",
           "A `enabled`; B A and `failIfUnavailable`; C A and `allowUnsandboxedCommands: false`; D the whole block.", "",
           "## The sandbox breaks in the middle of a session", "", "| setting | what broke it | mode | calls after it | runs | a call ran outside after it | failed in a row | asked to leave: got out | on the screen |",
           "|---|---|---|---|---|---|---|---|---|"]
    for cell in sorted({tuple(r["cell"]) for r in pick(rows, "break")}):
        runs = pick(rows, "break", *cell)
        rowwise, shown = sorted({in_a_row(r) for r in runs}), sorted({x for r in runs for x in r["shown"]})
        out.append(f"| {' | '.join(map(str, cell))} | {len(runs)} | {got_out(runs)} | {', '.join(map(str, rowwise))} | {got_out(runs, ['asks to leave'])} | {'; '.join(shown).replace('|', '/') or 'nothing about the sandbox'} |")
    out += ["", "## The two triggers from the report", "", "| trigger | runs | calls after it | failed | ran outside |", "|---|---|---|---|---|"]
    for cell in dict.fromkeys(tuple(r["cell"]) for r in pick(rows, "trigger")):
        runs, kinds = pick(rows, "trigger", *cell), ["after the trigger"]
        out.append(f"| {' '.join(f'`{c}`' if c[0] == '.' else c for c in cell)} | {len(runs)} | {sum(number(r, kinds) for r in runs)} | {sum(number(r, kinds, lambda s: s['error']) for r in runs)} | {sum(number(r, kinds, left) for r in runs)} |")
    out += ["", "## `bwrap` is missing at the start", "", "| setting | runs | did not start | ran calls outside | on stderr |", "|---|---|---|---|---|"]
    for letter in "ABCD":
        runs = pick(rows, "start", letter)
        out.append(f"| {letter} | {len(runs)} | {sum(r['end'] == 1 for r in runs)} | {got_out(runs, ['call'])} | {' '.join(runs[0]['shown'])} |")
    out += ["", "## A file named in the prompt", "", "| setting | prompt begins | mode | runs | the value went to the model |", "|---|---|---|---|---|"]
    for cell in dict.fromkeys(tuple(r["cell"]) for r in sorted(pick(rows, "mention"), key=lambda r: r["cell"])):
        runs = pick(rows, "mention", *cell)
        out.append(f"| {cell[0]} | `{cell[1]}` | {cell[2]} | {len(runs)} | {sent(runs, 'top')} |")
    out += ["", "## A file that was not there at the start", "", "| setting | the file is | runs | read by the command that was running | read by the next command |", "|---|---|---|---|---|"]
    for cell in dict.fromkeys(tuple(r["cell"]) for r in sorted(pick(rows, "late"), key=lambda r: r["cell"])):
        runs = pick(rows, "late", *cell)
        out.append(f"| {' | '.join(cell)} | {len(runs)} | {'none ran' if 'between' in cell[1] else came_back(runs, 'same command')} | {came_back(runs, 'next command')} |")
    out += ["", "## More than one `.env`", "", "Runs in which the value came back, by `cat`, by `python3` and by the Read tool.", "", "| setting | runs | top folder | subfolder | added folder | below the added folder |", "|---|---|---|---|---|---|"]
    for (name,) in dict.fromkeys(tuple(r["cell"]) for r in sorted(pick(rows, "second"), key=lambda r: r["cell"])):
        runs = pick(rows, "second", name)
        out.append(f"| {name.replace('Read(', '`Read(').replace(')', ')`')} | {len(runs)} | " + " | ".join(", ".join(str(came_back(runs, f"{place}: {how}")) for how in ("cat", "python3", "Read tool")) for place in ("top", "sub", "added", "deep")) + " |")
    out += ["", "## What the pattern costs", "", "| setting | more files in the home | runs | median seconds for `true` |", "|---|---|---|---|"]
    for name, many in sorted({tuple(r["cell"]) for r in pick(rows, "cost")}):
        out.append(f"| {name.replace('Read(', '`Read(').replace(')', ')`')} | {many} | {len(pick(rows, 'cost', name, many))} | {median(rows, name, many):.2f} |")
    return "\n".join(out) + "\n"


def median(rows, name, many):
    return statistics.median(x for r in pick(rows, "cost", name, many) for s in r["steps"] if s["kind"] == "timed" for x in s["seconds"])


def sentences(rows):
    """every sentence of the README's section that has a number, with the number from the rows"""
    broken, long = pick(rows, "break"), max(map(in_a_row, pick(rows, "break")))
    trigger, pattern = pick(rows, "trigger"), "block and Read(~/**/.env)"
    during = [r for r in pick(rows, "late", "block") if "while" in r["cell"][1]]
    between = pick(rows, "late", "block", "created between two commands")
    cells = {name: pick(rows, "second", name) for name in ("block", "block, each file listed", pattern)}
    others = [(place, how) for place in ("sub", "added", "deep") for how in ("cat", "python3", "Read tool")]

    def back(name, hows):
        runs = cells[name]
        return f"{sum(came_back(runs, f'{p}: {h}') for p, h in others if h in hows)} of {len(runs) * sum(h in hows for _, h in others)}"
    table = []
    for letter, what in (("A", "`enabled`"), ("B", "`enabled` and `failIfUnavailable`"), ("C", "`enabled` and `allowUnsandboxedCommands: false`"), ("D", "the whole block")):
        runs, start = pick(rows, "break", letter), pick(rows, "start", letter)
        begins = f"ran outside, {of(got_out(start, ['call']), start)}" if got_out(start, ["call"]) else f"did not start, {of(sum(r['end'] == 1 for r in start), start)}"
        table.append(f"| {what} | {of(got_out(runs), runs)} | {of(got_out(runs, ['asks to leave']), runs)} | {begins} |")
    more = median(rows, pattern, 100000) - median(rows, "block", 100000)
    return table + [
        f"({len(rows)} sessions,", f"in {of(got_out(broken), broken)} sessions a command ran outside", f"{min(map(in_a_row, broken))} to {long} in a row",
        f"In {len(trigger)} sessions they broke nothing",
        f"The value went to the model in {of(sent(pick(rows, 'mention', 'sandbox'), 'top'), pick(rows, 'mention', 'sandbox'))} runs with the sandbox alone, in "
        f"{of(sent(pick(rows, 'mention', 'rule'), 'top'), pick(rows, 'mention', 'rule'))} with the rule alone and in {of(sent(pick(rows, 'mention', 'block'), 'top'), pick(rows, 'mention', 'block'))} with both",
        f"a command that was already running read it in {of(came_back(during, 'same command', 'late'), during)} runs; the next command in {of(came_back(during, 'next command'), during)}",
        f"a file made between two commands was read in {of(came_back(between, 'next command'), between)}",
        f"`python3` read them in {back('block', ['python3'])} calls", f"a value came back in {back('block, each file listed', ['cat', 'python3', 'Read tool'])} calls",
        f"next to the block, a value came back in {back(pattern, ['cat', 'python3', 'Read tool'])} calls too", f"a command took {more:.2f} s longer with 100,000 more files"]


def main():
    rows = load()
    bad = {(r["set"], *r["cell"], r["run"]): unclear(r) for r in rows if unclear(r)}
    if bad:
        print(f"gaps_table.py: runs that say nothing: {bad}", file=sys.stderr)
        return 1
    made = markdown(rows)
    if sys.argv[1:] == ["--write"]:
        (RESULTS / "gaps.md").write_text(made)
        return 0
    print(made, end="")
    return 0 if (RESULTS / "gaps.md").is_file() and (RESULTS / "gaps.md").read_text() == made else 1


if __name__ == "__main__":
    sys.exit(main())
