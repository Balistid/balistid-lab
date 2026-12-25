#!/usr/bin/env python3
# Existing tool: none found (searched the web and arXiv for a count of sandbox_mode in public Codex configs, 2026-12-25)
"""How many public projects switch such a rule off?  python3 -I count.py          the numbers of README.md, checked against ../results/
                                                 python3 -I count.py RAW.jsonl   makes ../results/files.csv, without names, from the download, and the picture
"""
import csv
import random
import sys
import tomllib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MODES = ("workspace-write", "danger-full-access", "read-only")


def row(text):
    """(what stands at the top level, approval_policy is never, chooses default_permissions)"""
    try:
        config = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return "not readable", "", ""
    mode = config.get("sandbox_mode")
    return mode if mode in MODES else "none" if mode is None else "other", int(config.get("approval_policy") == "never"), int("default_permissions" in config)


def make(raw):
    import json
    files = [json.loads(line) for line in Path(raw).read_text().splitlines()]
    same = {}
    rows = []
    random.shuffle(files)       # so that the order says nothing about the names
    for f in files:
        name = f["repo"].split("/")[1].lower()
        rows.append([*row(f["text"]), int("dotfiles" in name or "config" in name), same.setdefault(f["text"], len(same) + 1)])
    with open(HERE / "results/files.csv", "w", newline="") as out:
        csv.writer(out, lineterminator="\n").writerows([["sandbox_mode", "approval_policy never", "default_permissions", "home settings", "text"], *rows])


def numbers():
    files = list(csv.DictReader((HERE / "results/files.csv").read_text().splitlines()))
    active = [f for f in files if f["sandbox_mode"] in MODES]
    by = Counter(f["sandbox_mode"] for f in files)
    n = {"files": len(files), "active": len(active), "not readable": by["not readable"], "none": by["none"], **{m: by[m] for m in MODES},
         "full access, never asks": sum(f["sandbox_mode"] == MODES[1] and f["approval_policy never"] == "1" for f in active),
         "with a profile": sum(f["default_permissions"] == "1" for f in active), "home settings": sum(f["home settings"] == "1" for f in active), "different texts": len({f["text"] for f in active})}
    return {k: f"{v:,}" for k, v in n.items()}


def picture():
    n = numbers()
    font = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 230" width="720" height="230" {font} font-size="14" fill="#1f2328">',
           '<rect width="720" height="230" rx="8" fill="#ffffff"/>',
           f'<text x="24" y="32" font-size="16" font-weight="600">{n["active"]} public projects set sandbox_mode</text>']
    for i, mode in enumerate(MODES):
        y, wide = 58 + 44 * i, round(400 * int(n[mode].replace(",", "")) / int(n[MODES[0]].replace(",", "")))
        out += [f'<text x="24" y="{y + 17}">{mode}</text>', f'<rect x="180" y="{y}" width="{wide}" height="24" rx="4" fill="#e8590c"/>', f'<text x="{190 + wide}" y="{y + 17}">{n[mode]}</text>']
    out += ['<text x="24" y="212" font-size="12" fill="#57606a">In .codex/config.toml, as found by GitHub\'s code search on 25 December 2026. No share of all projects.</text>', "</svg>"]
    return "\n".join(out) + "\n"


def cage():
    """(how, setup, project's file) -> can the command read .env?"""
    return {(r["how"], r["setup"], r["project's config.toml"]): r["reads .env"] for r in csv.DictReader((HERE / "results/cage.csv").read_text().splitlines())}


def wrong():
    n, page = numbers(), (HERE / "README.md").read_text()
    lines = [f"**{n['active']} public projects**", f"| `workspace-write` | {n['workspace-write']} |", f"| `danger-full-access` | {n['danger-full-access']} |", f"| `read-only` | {n['read-only']} |",
             f"{n['full access, never asks']} of the {n['danger-full-access']}", f"{n['files']} files", f"{n['home settings']} look like", f"{n['with a profile']} also choose", f"{n['different texts']} different texts",
             f"{n['none']} have no such line", f"{n['not readable']} are not readable"]
    out = [f"not in README.md: {x}" for x in lines if x not in page] + ["the picture is not that of the data"] * ((HERE / "results/projects.svg").read_text() != picture())
    for (how, setup, project), answer in cage().items():
        opens = setup.startswith("no rule") or setup in ("rule, project trusted", "rule and sandbox_mode in the user's own file") and project != "no file"
        if answer != ("yes" if opens else "no"):
            out.append(f"not as README.md says: {how}, {setup}, {project}: {answer}")
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1:
        make(sys.argv[1])
        (HERE / "results/projects.svg").write_text(picture())
    for name, value in numbers().items():
        print(f"{value:>6}  {name}")
    print("\n".join(wrong()) or "README.md says what the data say")
    sys.exit(bool(wrong()))
