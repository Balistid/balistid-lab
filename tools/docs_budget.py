#!/usr/bin/env python3
# Existing tool: Vale (https://vale.sh): could cap prose per scope, but adds a binary and a style package for one number per file.
"""Prose caps: each capped file stays within its line cap and within lines * 120 bytes.

  python3 -I tools/docs_budget.py [--range BASE..HEAD]

Measures the blob committed in HEAD's tree, or in the tree of every commit in the range, not the checked-out file. A
capped file that does not exist passes; a path no pattern matches is not checked. '*' never crosses a '/'. Exit 1
with one line per file over a cap.
"""
import argparse
import fnmatch
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# The first matching pattern wins. RESEARCH.md is a register whose rows are 1.2-2.5 kB each (10.9 kB on 2026-12-03)
# and docs/claims-audit.md a sentence-by-sentence audit record (39 kB): their caps leave room for growth by design.
# RESEARCH.md reached 30 kB with row 22 (19 Dec 2026), a row every few days: 400 lines leave room for about 30 more.
CAPS = (("README.md", 120), ("LIMITS.md", 160), ("SECURITY.md", 60), ("ENGINEERING.md", 160),
        ("RESEARCH.md", 400), ("adr/*.md", 200), ("experiments/*/README.md", 250),
        ("docs/claims-audit.md", 500), ("docs/*.md", 200), (".github/pull_request_template.md", 40))
BYTES_PER_LINE = 120


def cap_of(path):
    parts = path.split("/")
    for pattern, cap in CAPS:
        pats = pattern.split("/")
        if len(parts) == len(pats) and all(fnmatch.fnmatchcase(p, q) for p, q in zip(parts, pats)):
            return cap
    return None


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def check(repo, rev="HEAD"):
    """[problem] for every capped file of one commit's tree"""
    problems = []
    for record in git(repo, "ls-tree", "-r", "-z", "--full-tree", rev).split(b"\0"):
        if not record:
            continue
        meta, name = record.split(b"\t", 1)
        path, (kind, sha) = name.decode("utf-8", "surrogateescape"), meta.split()[1:3]
        cap = cap_of(path)
        if cap is None or kind != b"blob":
            continue
        if meta.split()[0] == b"120000":
            problems.append(f"{path}: a symlink, not a file")
            continue
        data = git(repo, "cat-file", "blob", sha.decode())
        lines = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
        if lines > cap:
            problems.append(f"{path}: {lines} lines > cap {cap}")
        if len(data) > cap * BYTES_PER_LINE:
            problems.append(f"{path}: {len(data)} bytes > cap {cap * BYTES_PER_LINE}")
    return problems


def main(argv=None, repo=REPO):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--range", dest="rev_range", help="check the tree of every commit in this range")
    args = parser.parse_args(argv)
    if args.rev_range:
        shas = git(repo, "rev-list", "--reverse", "--end-of-options", args.rev_range, "--").decode().split()
        problems = [f"{sha[:12]}: {p}" for sha in shas for p in check(repo, sha)]
        if not shas:
            problems = [f"{args.rev_range}: no commit in the range"]
    else:
        problems = check(repo)
    for p in problems:
        print(f"docs-budget: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
