#!/usr/bin/env python3
# Existing tool: alint file_header (https://alint.org; repolinter's file-starts-with is archived): same check, not adopted to keep CI on python3 without a new binary.
"""ENGINEERING.md rule R9: each source file says which existing tool it checked before it was written.

  python3 -I tools/existing_tool.py [--range BASE..HEAD]

Every *.py, *.sh, *.go and *.mjs file and every executable file under tools/ and experiments/<experiment>/harness/
needs, within its first 15 lines, "Existing tool: <name, URL>: <why it is not enough>" or "Existing tool: none found (searched <where>, <date>)".
Not checked: tools/tests/test_*.py, and the sandbox-walls files whose bytes reach its guest image (guest/ and the fake
API's main.go, compiled with its line numbers into the image), which get the header with the next image. Measures the blob committed in HEAD's
tree, or in the tree of every commit in the range. Exit 1 with one line per file without a header.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PLACE = re.compile(r"^(?:tools|experiments/[^/]+/harness)/")
EXTENSION = re.compile(r"\.(?:py|sh|go|mjs)$")
SKIP = re.compile(r"^tools/tests/test_[^/]+\.py$|^experiments/2026-11-29-sandbox-walls/harness/(?:guest/|tools/mockapi/main\.go$)")
HEADER = re.compile(r"Existing tool: (?:none found \(searched [^)<]+\)|[^\s<][^<]*?: [^\s<])")
LINES = 15


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def check(repo, rev="HEAD"):
    """[problem] for every source file of one commit's tree without the header"""
    problems = []
    for record in git(repo, "ls-tree", "-r", "-z", "--full-tree", rev).split(b"\0"):
        if not record:
            continue
        meta, name = record.split(b"\t", 1)
        path, (kind, sha) = name.decode("utf-8", "surrogateescape"), meta.split()[1:3]
        mode = meta.split()[0]
        if kind != b"blob" or not PLACE.match(path) or SKIP.search(path) or \
                not (EXTENSION.search(path) or mode in (b"100755", b"120000")):
            continue
        if mode == b"120000":
            problems.append(f"{path}: a symlink, not a file")
            continue
        head = git(repo, "cat-file", "blob", sha.decode()).decode("utf-8", "replace").splitlines()[:LINES]
        if not any(HEADER.search(line) for line in head):
            problems.append(f"{path}: no 'Existing tool:' line in its first {LINES} lines")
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
        print(f"existing-tool: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
