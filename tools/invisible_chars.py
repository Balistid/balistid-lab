#!/usr/bin/env python3
# Existing tool: anti-trojan-source (https://github.com/lirantal/anti-trojan-source): bidi controls only, needs node; editorconfig-checker checks whitespace, not these characters; not adopted to keep CI on python3.
"""No invisible character in a committed source file.

  python3 -I tools/invisible_chars.py

Every *.py, *.sh, *.go, *.toml, *.yml and *.yaml blob of HEAD's tree, outside experiments/*/results/ (run data), must
not hold U+2028, U+2029, U+00A0, U+FEFF, U+200B, U+200C, U+200D or U+2060: an escape decoded into the character itself
changes the source while reading the same. Exit 1 with one line per character, its file, line and code point.
"""
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
EXTENSION = re.compile(r"\.(?:py|sh|go|toml|ya?ml)$")
SKIP = re.compile(r"^experiments/[^/]+/results/")
INVISIBLE = re.compile("[\u2028\u2029\u00a0\ufeff\u200b\u200c\u200d\u2060]")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def check(repo, rev="HEAD"):
    """[problem] for every invisible character in one commit's source files"""
    problems = []
    for record in git(repo, "ls-tree", "-r", "-z", "--full-tree", rev).split(b"\0"):
        if not record:
            continue
        meta, name = record.split(b"\t", 1)
        path, (kind, sha) = name.decode("utf-8", "surrogateescape"), meta.split()[1:3]
        if kind != b"blob" or not EXTENSION.search(path) or SKIP.search(path):
            continue
        text = git(repo, "cat-file", "blob", sha.decode()).decode("utf-8", "replace")
        for number, line in enumerate(text.split("\n"), 1):
            problems += [f"{path}:{number}: U+{ord(m.group()):04X}" for m in INVISIBLE.finditer(line)]
    return problems


def main(repo=REPO):
    problems = check(repo)
    for p in problems:
        print(f"invisible-chars: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
