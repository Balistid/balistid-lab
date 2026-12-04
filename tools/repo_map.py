#!/usr/bin/env python3
# Existing tool: Chromium OS check-readme.py (chromium.googlesource.com, platform2/common-mk): tied to Chromite, its heading and directories on disk, not git's index.
"""The README's repository map names every top-level entry git tracks, and only paths git tracks.

  python3 -I tools/repo_map.py

Reads README.md and the file list from git's index. The map is the table inside the <details> block whose summary
is "Repository map"; a row's path is the backticked text in its first column, a directory written with a trailing
'/'. Every tracked top-level directory and file needs a row, except those in UNMAPPED; deeper paths need none, but a
row may name one. Exit 1 with one line per problem.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
UNMAPPED = {"LICENSE", "README.md", ".gitignore", ".gitattributes"}
BLOCK = re.compile(r"<details>\s*<summary>(.*?)</summary>(.*?)</details>", re.S)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def mapped(readme):
    """the backticked paths in the map table's first column, or None without a map block"""
    for summary, table in BLOCK.findall(readme):
        if re.sub(r"<[^>]*>", "", summary).strip() == "Repository map":
            return {path for line in table.splitlines() if line.startswith("|") and line.count("|") >= 2
                    for path in re.findall(r"`([^`]+)`", line.split("|")[1])}
    return None


def check(repo):
    """[problem] for the index of one repository"""
    tracked = {os.fsdecode(p) for p in git(repo, "ls-files", "-z").split(b"\0") if p}
    if "README.md" not in tracked:
        return ["README.md: not tracked"]
    rows = mapped(git(repo, "cat-file", "blob", ":README.md").decode("utf-8", "replace"))
    if rows is None:
        return ["README.md: no <details> Repository map block"]
    top = {p.split("/")[0] + "/" if "/" in p else p for p in tracked}
    problems = [f"README.md: the repository map has no row for `{e}`" for e in sorted(top - UNMAPPED - rows)]
    for row in sorted(rows):
        if not (row in tracked or row.endswith("/") and any(p.startswith(row) for p in tracked)):
            problems.append(f"README.md: the repository map names `{row}`, which git does not track")
    return problems


def main(repo=REPO):
    problems = check(repo)
    for p in problems:
        print(f"repo-map: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
