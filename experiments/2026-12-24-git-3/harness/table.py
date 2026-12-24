#!/usr/bin/env python3
# Existing tool: stackness.dev, "Git SHA-256 repository compatibility" (https://stackness.dev/blog): tests git libraries, not everyday tools.
"""The tables, the counts and the chart of everyday-tools.md, made from ../results/runs.jsonl:  python3 -I table.py [--write]

What a row is called and where its failure stands in a tracker is written by hand in rows.json. Everything else is counted.
--write puts the tables between the marks in everyday-tools.md and writes results/all-rows.md and results/tools.svg; without it the script exits 1 when one of them differs.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROWS = json.loads((HERE / "harness/rows.json").read_text())
VERSIONS = json.loads((HERE / "harness/versions.json").read_text())
ARMS = {"sha1": "SHA-1 (control)", "sha256": "SHA-256", "g3repo": "made by a plain `git init` of 3.0", "def256": "SHA-1, today's git set to SHA-256", "git3": "SHA-1, the user has 3.0",
        "git3pin": "the same with `init.defaultObjectFormat=sha1`", "git3new": "SHA-256, the user has 3.0", "nowexpl": "SHA-1, today's git, bareRepository=explicit", "git3expl": "SHA-1, 3.0, bareRepository=explicit written out",
        "git3bare": "SHA-1, 3.0, bareRepository=all", "g3bare": "made by 3.0, bareRepository=all"}
FETCH, LOCAL = ("sha1", "sha256", "def256", "git3", "git3pin", "git3new"), ("sha1", "sha256", "g3repo")
SAID = re.compile(r"mismatched algorithms: [^/\n]*|cannot use bare repository|the receiving end does not support this repository's hash algorithm|unknown (?:remote )?object format 'sha256'|cannot add a submodule of a different hash algorithm|Invalid git commit hash"
                  r"|Unknown tag|Couldn't find match for|could not be resolved|unknown repository extension found: refstorage|unsupported extension name extensions.refstorage|unsupported storage backend, such as reftable|Failed to load status data|No blame exist"
                  r"|Invalid revision range|invalid literal for int\(\)|does not have a commit checked out")
SILENT = {"cargo.package-dirty": "nothing, and packs them", "cargo.package": "nothing, and leaves it out", "lazygit.first-commit": "nothing, the list is empty", "delta.submodule": "nothing, and drops the old commit",
          "tig.look": "nothing, and cuts it to 40 characters", "starship.prompt": "nothing, and leaves the commit out"}
CHART = {"uv": "uv.install", "pre-commit": "pre-commit.hookrepo", "Composer, by tag": "composer.install", "Cargo": "cargo.install", "Yarn 1": "yarn1.install", "Yarn 4": "yarn4.install", "npm": "npm.install", "pnpm 12.30.1": "pnpm-12.30.1.install",
         "Bun": "bun.install", "pip": "pip.install", "Poetry": "poetry.install", "Go": "go.install", "Bundler": "bundler.install"}


def load():
    """{row: {arm: its different runs}}; stops when a cell does not have three runs"""
    out = {}
    for line in (HERE / "results/runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        out.setdefault(r["row"], {})[r["arm"]] = r["runs"]
        if sum(x["times"] for x in r["runs"]) != 3:
            raise SystemExit(f"{r['row']} {r['arm']}: not three runs")
    return out


def cell(data, row, arm):
    """the outcome of a cell; void when the same thing does not work with SHA-1 either"""
    if arm not in data[row]:
        return "not run"
    if arm != "sha1" and cell(data, row, "sha1") != "WORKS":
        return "void"
    found = {r["outcome"] for r in data[row][arm]}
    return found.pop() if len(found) == 1 else "MIXED"


def said(data, row, arm):
    """the part of the message that names the cause"""
    if cell(data, row, arm) == "WORKS":
        return "works"
    if row in SILENT:
        return SILENT[row]
    return f"`{SAID.search(data[row][arm][0]['quote']).group(0).strip()}`"


def broken(data, arm, kind):
    """rows of everyday-tools.md that do not work in this arm; the second look at lock files is only in all-rows.md"""
    return [r for r in ROWS if r in data and set(kind) <= set(data[r]) and cell(data, r, arm) not in ("WORKS", "void")]


def tables(data):
    works = lambda row, arm: "works" if cell(data, row, arm) == "WORKS" else "**fails**"
    old = ["| what you do, all with SHA-1 repositories | what git says under 3.0 | today's git with SHA-256 as default | 3.0 with the first line | upstream |", "|---|---|---|---|---|"]
    old += [f"| {ROWS[r][0]} | {said(data, r, 'git3')} | {works(r, 'def256')} | {works(r, 'git3pin')} | {ROWS[r][1]} |" for r in broken(data, "git3", FETCH)]
    new = ["| what fails, with today's git | what it says | upstream |", "|---|---|---|"]
    new += [f"| {ROWS[r][0]} | {said(data, r, 'sha256')} | {ROWS[r][1]} |" for r in broken(data, "sha256", FETCH) if r not in ("git.firstpush", "git.initfetch")]
    local = [r for r in ROWS if r in data and "git3" not in data[r] and {cell(data, r, a) for a in ("sha256", "g3repo")} & {"SILENTLY WRONG", "CRASH", "CLEAR ERROR", "CONFUSING ERROR"}]
    inside = ["| tool | in a SHA-256 repository | in one made by 3.0 | upstream |", "|---|---|---|---|"]
    inside += [f"| {ROWS[r][0]} | {said(data, r, 'sha256')} | {said(data, r, 'g3repo') if 'g3repo' in data[r] else 'not run'} | {ROWS[r][1]} |" for r in local]
    return {name: "\n".join(t) + "\n" for name, t in (("old", old), ("new", new), ("inside", inside))}


def all_rows(data, tools):
    out = ["# Every row and every cell", "Made by `harness/table.py` from [runs.jsonl](runs.jsonl). Each cell is three runs with the same outcome.",
           "`NO LOCK`: nothing was installed, so there was no lock file to look at. `void`: it does not work with SHA-1 either. `CLEAR ERROR`: the message names the hash or the format."]
    for title, arms in (("The repository is a dependency or a remote", FETCH), ("The tool is used inside the repository", LOCAL)):
        out += ["", f"## {title}", "", "| row | tool | " + " | ".join(ARMS[a] for a in arms) + " |", "|---" * (len(arms) + 2) + "|"]
        out += [f"| `{r}` | {tools[r]} {VERSIONS.get(tools[r], '')} | " + " | ".join(cell(data, r, a) for a in arms) + " |" for r in sorted(data) if ("git3pin" in data[r]) == (arms == FETCH) and r != "composer.bare"]
    out += ["", "## With `safe.bareRepository` set by hand", ""]
    out += [f"- `{r}`, {ARMS[a]}: {cell(data, r, a)}" for r in sorted(data) for a in data[r] if a in ("nowexpl", "git3expl", "git3bare", "g3bare") or r == "composer.bare"]
    out += ["", "## What was printed", "", "`$W` is the folder of the run, `~` its home folder, `$R` the folder of the tools. Cut at 600 characters."]
    seen = {}
    for r in sorted(data):
        for a, runs in data[r].items():
            for x in runs:
                if x["outcome"] not in ("WORKS", "NO LOCK"):
                    seen.setdefault((r, x["outcome"], " ".join(x["quote"].split())), []).append(ARMS[a])
    out += [f"- `{r}`, {o}, {'; '.join(where)}\n  > {text}" for (r, o, text), where in seen.items()]
    return "\n".join(out) + "\n"


def tools_of():
    return {r["row"]: r["tool"] for r in map(json.loads, (HERE / "results/runs.jsonl").read_text().splitlines())}


def facts(data):
    fine = lambda arm: [name for name, row in CHART.items() if cell(data, row, arm) == "WORKS"]
    names = {re.sub(r"^(Yarn|git) .*| \(newest\)|, git-fetch-with-cli", r"\1", t) for t in tools_of().values()}
    return {"rows": len(data), "cells": sum(map(len, data.values())), "tools": len(names), "runs": sum(x["times"] for arms in data.values() for runs in arms.values() for x in runs), "old fine": fine("git3"), "sha256 fine": fine("sha256")}


def sentences(data):
    """the parts of everyday-tools.md that hold a count or a list"""
    f = facts(data)
    say = lambda names: ", ".join(names[:-1]) + " and " + names[-1]
    return [f"{f['tools']} everyday tools", f"{f['rows']} rows, {f['cells']} cells, {f['runs']} runs", f"No trouble with ordinary repositories: {say(f['old fine'])}", f"These install it: {say(f['sha256 fine'])}"]


def chart(data):
    font = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
    high = 92 + 30 * len(CHART) + 14
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 {high}" width="520" height="{high}" {font} font-size="15" fill="#1f2328">', f'<rect width="520" height="{high}" rx="8" fill="#ffffff"/>',
           '<text x="16" y="30" font-size="17" font-weight="600">Installing from a git repository</text>',
           '<text x="180" y="58" font-size="13" fill="#57606a">an ordinary SHA-1 repository,</text>', '<text x="180" y="75" font-size="13" fill="#57606a">you have the 3.0 preview</text>',
           '<text x="365" y="58" font-size="13" fill="#57606a">a SHA-256 repository,</text>', '<text x="365" y="75" font-size="13" fill="#57606a">you have today\'s git</text>']
    for i, (name, row) in enumerate(CHART.items()):
        y = 92 + 30 * i
        out.append(f'<text x="16" y="{y + 17}">{name}</text>')
        for x, arm in ((180, "git3"), (365, "sha256")):
            ok = cell(data, row, arm) == "WORKS"
            out += [f'<rect x="{x}" y="{y}" width="120" height="24" rx="4" fill="{"#ddf4ff" if ok else "#bc4c00"}"/>', f'<text x="{x + 12}" y="{y + 17}" fill="{"#0a3069" if ok else "#ffffff"}"{"" if ok else " font-weight=\"600\""}>{"works" if ok else "fails"}</text>']
    return "\n".join(out + ["</svg>"]) + "\n"


def main(args):
    data, readme = load(), HERE / "everyday-tools.md"
    text = old = readme.read_text()
    for name, table in tables(data).items():
        head, mark, rest = text.partition(f"<!-- {name} -->\n")
        _, end, tail = rest.partition(f"<!-- /{name} -->\n")
        if not end:
            raise SystemExit(f"everyday-tools.md has no place for the table {name}")
        text = head + mark + table + end + tail
    made = {HERE / "results/tools.svg": chart(data), HERE / "results/all-rows.md": all_rows(data, tools_of()), readme: text}
    if args == ["--write"]:
        for path, new in made.items():
            path.write_text(new)
        return 0
    flat = " ".join(old.split())
    for part in sentences(data):
        print("     " if part in flat else "GONE ", part)
    return int(any(not p.exists() or p.read_text() != new for p, new in made.items()) or any(s not in flat for s in sentences(data)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
