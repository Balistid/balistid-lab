#!/usr/bin/env python3
# Existing tool: Vale (https://vale.sh): could cap prose per scope, but adds a binary and a style package for one number per file.
"""Prose caps: each capped file stays within its line cap and within lines * 120 bytes. Words, from 2026-12-19: the
front page README.md has at most 400 words of prose, and an experiment's README dated 2026-12-19 or later opens with
"## In short" directly under the H1, at most 250 words long, and references an .svg that is in the tree (ENGINEERING.md
rule 11). Prose leaves out fenced code, tables, HTML comments, tags with their attributes, images, link targets and
(on the front page) <details> blocks; an unclosed fence or <details> hides nothing.

  python3 -I tools/docs_budget.py [--range BASE..HEAD]

Measures the blob committed in HEAD's tree, or in the tree of every commit in the range, not the checked-out file. A
capped file that does not exist passes; a path no pattern matches is not checked. '*' never crosses a '/'. Exit 1
with one line per file over a cap.
"""
import argparse
import fnmatch
import posixpath
import re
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
FRONT_PAGE_WORDS = 400
IN_SHORT_WORDS = 250
IN_SHORT_FROM = "2026-12-19"  # the date of the rule: older experiments are exempt by it, with no list
EXPERIMENT_README = re.compile(r"experiments/(\d{4}-\d{2}-\d{2})-[^/]+/README\.md")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$", re.M | re.S)
COMMENT = re.compile(r"<!--.*?-->", re.S)
DETAILS = re.compile(r"<details\b[^>]*>.*?</details\s*>", re.S | re.I)
TABLE_ROW = re.compile(r"^ {0,3}\|.*$", re.M)
IMAGE = re.compile(r"!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])")
LINK = re.compile(r"\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])")
TAG = re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s+[^\s=<>/\"']+(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s\"'<>]+))?)*\s*/?>", re.S)
LIST_MARK = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])[ \t]+", re.M)
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*$", re.M)
SVG_REF = re.compile(r"([^\s\"'()<>\[\]]+\.svg)(?:[?#][^\s\"')>\]]*)?(?=[\s\"')>\]]|$)")


def cap_of(path):
    parts = path.split("/")
    for pattern, cap in CAPS:
        pats = pattern.split("/")
        if len(parts) == len(pats) and all(fnmatch.fnmatchcase(p, q) for p, q in zip(parts, pats)):
            return cap
    return None


def words(text, details=True):
    """number of words of prose in markdown text"""
    for pattern, sub in ((FENCE, "\n"), (COMMENT, ""), (DETAILS, "") if details else (COMMENT, ""), (TABLE_ROW, ""),
                         (IMAGE, ""), (LINK, r"\1"), (TAG, " "), (LIST_MARK, "")):
        text = pattern.sub(sub, text)
    return sum(1 for word in text.split() if re.search(r"\w", word))


def in_short(text):
    """the words of the '## In short' section, or None when it is not the first H2 right under the H1"""
    body = COMMENT.sub("", FENCE.sub("\n", text))
    heads = list(HEADING.finditer(body))
    if len(heads) < 2 or body[:heads[0].start()].strip() or body[heads[0].end():heads[1].start()].strip():
        return None
    if (len(heads[0].group(1)), len(heads[1].group(1)), heads[1].group(2)) != (1, 2, "In short"):
        return None
    end = next((h.start() for h in heads[2:] if len(h.group(1)) <= 2), len(body))
    return words(body[heads[1].end():end])


def references_svg(path, text, paths):
    body = COMMENT.sub("", FENCE.sub("\n", text))
    for ref in SVG_REF.findall(body):
        if "://" not in ref:
            target = ref[1:] if ref.startswith("/") else posixpath.join(posixpath.dirname(path), ref)
            if posixpath.normpath(target) in paths:
                return True
    return False


def word_problems(path, text, paths):
    """[problem] for the front page and for an experiment README that the In-short rule covers"""
    if path == "README.md":
        count = words(text)
        return [f"{path}: {count} words of prose > cap {FRONT_PAGE_WORDS}"] if count > FRONT_PAGE_WORDS else []
    found = EXPERIMENT_README.fullmatch(path)
    if not found or found.group(1) < IN_SHORT_FROM:
        return []
    problems = []
    count = in_short(text)
    if count is None:
        problems.append(f'{path}: "## In short" must come right after the H1')
    elif count > IN_SHORT_WORDS:
        problems.append(f"{path}: In short is {count} words > cap {IN_SHORT_WORDS}")
    if not references_svg(path, text, paths):
        problems.append(f"{path}: no .svg of the tree is referenced")
    return problems


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def check(repo, rev="HEAD"):
    """[problem] for every capped file of one commit's tree"""
    problems = []
    records = [r.split(b"\t", 1) for r in git(repo, "ls-tree", "-r", "-z", "--full-tree", rev).split(b"\0") if r]
    paths = {name.decode("utf-8", "surrogateescape") for _, name in records}
    for meta, name in records:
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
        problems += word_problems(path, data.decode("utf-8", "replace"), paths)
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
