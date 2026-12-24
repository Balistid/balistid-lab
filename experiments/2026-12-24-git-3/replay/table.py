#!/usr/bin/env python3
# Existing tool: none found (searched GitHub and the web for a table of CI systems under the Git 3.0 defaults, 2026-12-24)
"""The table of replayed commands, the counts and the chart of README.md, made from ../results/replay.tsv and whole-tools.txt:
  python3 -I table.py [--write]     without --write it exits 1 when something differs

projects.json says which project a sequence of commands belongs to, where it was copied from and who reported it; the rest is counted.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
PROJECTS = json.loads((HERE / "replay/projects.json").read_text())
MARKS = ("<!-- replay -->\n", "<!-- /replay -->\n")
WHOLE = {"actions/checkout": ("env", None, None), "Jenkins": ("new-default", "new-default-variable-sha1", "new-default-config-sha1"), "BuildKit": ("new-default", "sha1-in-the-container", "config-in-container"),
         "Dagger": ("new-default", "sha1-in-the-container", "config-in-container")}


def cells():
    """{(sequence, arm): (outcome, first error)}; a run against github.com and one against the local copy must agree"""
    out = {}
    for line in (HERE / "results/replay.tsv").read_text().splitlines()[1:]:
        name, arm, _, outcome, error = line.split("\t")
        if out.setdefault((name, arm), (outcome, error))[0] != outcome:
            raise SystemExit(f"{name} {arm}: github.com and the local copy differ")
    return out


def whole():
    """{(tool, arm): did it work}, every line of whole-tools.txt; two lines of one arm must agree"""
    out = {}
    for line in (HERE / "results/whole-tools.txt").read_text().splitlines():
        if m := re.match(r"RESULT (buildkit|jenkins|dagger) \| (\S+) \| (.*)", line):
            tool, arm, rest = {"buildkit": "BuildKit", "jenkins": "Jenkins", "dagger": "Dagger"}[m[1]], m[2], m[3]
            good = "README there: yes" in rest
        elif m := re.match(r"RESULT (\S+) v\S+ (?:outcome|first=\w+ second)=(\w+) format=(\w+)", line):
            tool, arm, good = "actions/checkout", m[1], m[2] == "success" and m[3] == "sha1"
        else:
            continue
        if out.setdefault((tool, arm), good) != good:
            raise SystemExit(f"{tool} {arm}: two runs differ")
    return out


def fails(data, project):
    return [s for s in project["sequences"] if data[s["name"], "plain"][0] == "FAILS"]


def message(error):
    return "**A**" if "mismatched algorithms: client sha256; server sha1" in error else "**B**" if "couldn't find remote ref" in error else "**C**" if "not found in upstream" in error else error


def table(data):
    lines = ["| project | which commands | error | `GIT_DEFAULT_HASH=sha1` | `git config` line | reported before |", "|---|---|---|---|---|---|"]
    helps = lambda name, arm: "helps" if data[name, arm][0] == "WORKS" else "**no help**"
    for p in PROJECTS:
        for i, s in enumerate(fails(data, p)):
            name = f"{p['project']}" + (f" ({p['note']})" if p["note"] else "") if i == 0 else ""
            lines.append(f"| {name} | {s['what']} | {message(data[s['name'], 'plain'][1])} | {helps(s['name'], 'env')} | {helps(s['name'], 'config')} | {p['reported'] if i == 0 else ''} |")
    return "\n".join(lines) + "\n"


def facts(data):
    bad = [p["project"] for p in PROJECTS if fails(data, p)]
    return {"projects": len(PROJECTS), "sequences": sum(len(p["sequences"]) for p in PROJECTS), "fail": len(bad), "pass": [p["project"] for p in PROJECTS if p["project"] not in bad]}


def sentences(data):
    f = facts(data)
    return [f"{f['projects']} projects, {f['sequences']} sequences of commands", f"In {f['fail']} projects", f"The commands of {len(f['pass'])} projects passed: {', '.join(f['pass'][:-1])} and {f['pass'][-1]}",
            f"{len(WHOLE)} of these {f['projects']} I also ran whole", f"for the other {f['projects'] - len(WHOLE)} only the commands"]


def chart(runs):
    font = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 246" width="560" height="246" {font} font-size="15" fill="#1f2328">', '<rect width="560" height="246" rx="8" fill="#ffffff"/>',
           '<text x="16" y="30" font-size="17" font-weight="600">Fetching an ordinary repository, SHA-256 as the default</text>']
    for x, a, b in ((165, "no setting", ""), (295, "variable set", "to sha1"), (425, "git config set", "to sha1")):
        out += [f'<text x="{x}" y="58" font-size="13" fill="#57606a">{a}</text>', f'<text x="{x}" y="75" font-size="13" fill="#57606a">{b}</text>']
    for i, (tool, arms) in enumerate(WHOLE.items()):
        y = 92 + 36 * i
        out.append(f'<text x="16" y="{y + 19}">{tool}</text>')
        good = [runs[tool, a] if a else None for a in arms]
        if tool == "actions/checkout":
            good[1] = runs[tool, "config-fixed"]   # the default changed by git config, the variable set to sha1
        for x, ok in zip((165, 295, 425), good):
            fill, ink, word = ("#f6f8fa", "#57606a", "not run") if ok is None else ("#ddf4ff", "#0a3069", "works") if ok else ("#bc4c00", "#ffffff", "fails")
            out += [f'<rect x="{x}" y="{y}" width="118" height="28" rx="4" fill="{fill}"/>', f'<text x="{x + 12}" y="{y + 19}" fill="{ink}"{" font-weight=\"600\"" if word == "fails" else ""}>{word}</text>']
    return "\n".join(out + ["</svg>"]) + "\n"


def main(args):
    data, readme, svg = cells(), HERE / "README.md", HERE / "results/whole-tools.svg"
    text = readme.read_text()
    head, mark, rest = text.partition(MARKS[0])
    _, end, tail = rest.partition(MARKS[1])
    if not end:
        raise SystemExit("README.md has no place for the table")
    new, picture = head + mark + table(data) + end + tail, chart(whole())
    if args == ["--write"]:
        readme.write_text(new)
        svg.write_text(picture)
        return 0
    flat = " ".join(text.split())
    for part in sentences(data):
        print("     " if part in flat else "GONE ", part)
    return int(text != new or not svg.exists() or svg.read_text() != picture or any(s not in flat for s in sentences(data)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
