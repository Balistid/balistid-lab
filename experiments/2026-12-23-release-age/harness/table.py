#!/usr/bin/env python3
# Existing tool: none found (searched GitHub and the web for a command-by-command test of release-age settings, 2026-12-23)
"""The table of commands in README.md, made from results/cells.jsonl:  python3 -I table.py [--write]

--write puts it between the two marks in README.md and draws results/npm.svg; without it the script exits 1 when one of them differs.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MARKS = ("<!-- commands -->\n", "<!-- /commands -->\n")
COLUMNS = {"npm 11.21 and 12.2": ("npm@11.21.3", "npm@12.2.3"), "pnpm 12.30": ("pnpm@12.30.1",), "Yarn 4.19": ("yarn@4.19.0",), "Bun 1.5": ("bun@1.5.0",)}
ROWS = (("install without a lockfile, add, update", ("install", "add", "update")),
        ("`npm ci` or install, the lockfile already has the young version", ("frozen", "locked")),
        ("`npx`, `pnpm dlx`, `yarn dlx`, `bunx`", ("once",)),
        ("the same, the tool is still cached from an earlier run", ("once-cached",)),
        ("`audit fix`", ("audit-fix",)))
KNOWS = (11, 10, 0)   # the first npm that knows the setting
WHERE = {("project",): "if the setting is only in the project", ("project", "user"): "unless the setting is on the command line"}


def cells():
    return {(c["tool"], c["command"], c["gate"]): c["runs"] for c in map(json.loads, (HERE / "results/cells.jsonl").read_text().splitlines())}


def word(runs):
    """what one cell's three runs show; they must agree"""
    seen = {(r["version"], bool(r["exit"]), bool(r["said"])) for r in runs}
    if len(runs) != 3 or len(seen) != 1:
        raise SystemExit(f"the runs of a cell differ: {runs}")
    version, failed, said = seen.pop()
    if version is None and failed:
        return "error"
    return {"1.0.0": "old version", "1.1.0": "**young**"}[version] + ((", says so" if said else ", no message") if version == "1.1.0" else ", says so" if said else "")


def entry(data, tools, commands):
    """one entry of the table, over every tool, command and place of the setting that it stands for"""
    by_gate = {}
    for gate in ("project", "user", "command"):
        words = {word(data[t, c, gate]) for t in tools for c in commands if (t, c, gate) in data}
        if not words:
            return "no such command"
        if len(words) != 1:
            raise SystemExit(f"{tools} {commands} {gate}: {words}")
        by_gate[gate] = words.pop()
    if len(set(by_gate.values())) == 1:
        return by_gate["project"]
    young = tuple(g for g, w in by_gate.items() if w.startswith("**young**"))
    if young not in WHERE or {w for g, w in by_gate.items() if g not in young} != {"old version"}:
        raise SystemExit(f"{tools} {commands}: {by_gate}")
    return f"{by_gate[young[0]]}, {WHERE[young]}"


def answers(data):
    """what `npm config get min-release-age` answers with the setting in the project, by npm"""
    out = {}
    for (tool, command, gate), runs in data.items():
        if command == "config-get":
            seen = {(r["answer"], r["exit"]) for r in runs}
            if len(runs) != 3 or len(seen) != 1 or seen == {("7", 0)} and gate == "none":
                raise SystemExit(f"{tool}, config get, {gate}: {runs}")
            if gate == "project":
                out[tool[4:]] = seen.pop()[0]
    return out


def table(data):
    for (tool, command, gate), runs in data.items():
        if gate == "none" and command != "config-get" and word(runs) != "**young**, no message":
            raise SystemExit(f"{tool} {command}: the control did not install the young version, the row says nothing")
    lines = ["| what you run | " + " | ".join(COLUMNS) + " |", "|---" * (1 + len(COLUMNS)) + "|"]
    lines += [f"| {name} | " + " | ".join(entry(data, tools, commands) for tools in COLUMNS.values()) + " |" for name, commands in ROWS]
    return "\n".join(lines) + "\n"


def chart(data, releases):
    """what npm does with the line, by its version, and which Node brings that npm; releases: [node, npm] of node-npm.tsv"""
    number = lambda text: tuple(map(int, text.split(".")))
    bands = {"old": lambda v: v < (11,), "between": lambda v: (11,) <= v < KNOWS, "new": lambda v: v >= KNOWS}
    for band, tools, wanted in (("old", ("npm@10.9.9",), "**young**, no message"), ("between", ("npm@11.0.0", "npm@11.1.0"), "**young**, no message"),
                                ("between", ("npm@11.2.0", "npm@11.9.0"), "**young**, says so"), ("new", COLUMNS["npm 11.21 and 12.2"], "old version")):
        if not all(bands[band](number(t[4:])) and word(data[t, "install", "project"]) == wanted for t in tools):
            raise SystemExit(f"{tools}: the runs do not show what the chart says")
    brings = {band: [node for node, npm in releases if test(number(npm))] for band, test in bands.items()}
    majors = {band: {number(n)[0] for n in nodes} for band, nodes in brings.items()}
    first = min((n for n in brings["new"] if number(n)[0] == 24), key=number)
    if majors != {"old": {20, 22}, "between": {24}, "new": {24, 26}} or any(number(n) > number(first) for n in brings["between"]) \
            or min(number(npm) for _, npm in releases if bands["between"](number(npm))) < (11, 2):
        raise SystemExit("Node brings other npm versions than the chart says")
    rows = (("#bc4c00", "npm 10 ignores it", "It says nothing.", "Comes with Node 20 and 22."),
            ("#bc4c00", "npm 11 before 11.10 ignores it", "Since 11.2 it prints a warning.", f"Comes with Node 24 before {first}."),
            ("#0969da", "npm 11.10 or newer obeys it", "When it picks a version.", f"Comes with Node {first} and 26."))
    font = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 352" width="400" height="352" {font} fill="#1f2328">',
           '<rect width="400" height="352" rx="8" fill="#ffffff"/>',
           '<text x="12" y="32" font-size="19" font-weight="600">What npm does with min-release-age=7</text>']
    for i, (color, does, how, node) in enumerate(rows):
        y = 50 + 98 * i
        mark = "M-7 0 L-2 6 L8 -6" if "obeys" in does else "M-6 -6 L6 6 M6 -6 L-6 6"
        out += [f'<rect x="8" y="{y}" width="384" height="88" rx="6" fill="#f6f8fa"/>',
                f'<circle cx="34" cy="{y + 44}" r="16" fill="{color}"/>',
                f'<path d="{mark}" transform="translate(34 {y + 44})" fill="none" stroke="#ffffff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
                f'<text x="62" y="{y + 28}" font-size="19" font-weight="600">{does}</text>',
                f'<text x="62" y="{y + 52}" font-size="16" fill="#424a53">{how}</text>',
                f'<text x="62" y="{y + 74}" font-size="16" fill="#424a53">{node}</text>']
    return "\n".join(out + ["</svg>"]) + "\n"


def node_npm():
    return [(r[0], r[2]) for r in (line.split("\t") for line in (HERE / "results/node-npm.tsv").read_text().splitlines()[1:])]


def main(args):
    readme = HERE / "README.md"
    head, _, rest = readme.read_text().partition(MARKS[0])
    old, mark, tail = rest.partition(MARKS[1])
    new, drawing, picture = table(cells()), HERE / "results/npm.svg", chart(cells(), node_npm())
    if not mark:
        raise SystemExit("README.md has no place for the table")
    if args == ["--write"]:
        readme.write_text(head + MARKS[0] + new + mark + tail)
        drawing.write_text(picture)
    print(new, end="")
    return 0 if args == ["--write"] or (old, drawing.read_text()) == (new, picture) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
