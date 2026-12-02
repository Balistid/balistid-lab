#!/usr/bin/env python3
"""ENGINEERING.md rule 3: no host data or keys in the repository. CI runs this over every file in git's index.

  python3 -I tools/host_data.py

Reads each tracked file's content as git stores it (a symlink's target string too; no file is skipped as binary) and
fails (exit 1, one line per finding) on the maintainer's user name and on an API-key-shaped string anywhere, and on a
/home/<name> path unless it is
- under /home/dev, the guest's generic home, anywhere, with no second /home/ inside it; or
- exactly one of the five paths Claude Code 2.1.332 looks up inside the guest, standing on its own (not glued behind
  another path), and only in a run's exported observations:
  experiments/<experiment>/results/<result>/<run>-out/zdi/... A registered result keeps those files unreduced,
  because the run ledger's evidence digest covers every one of them byte for byte.
The patterns are assembled from pieces so this file does not match itself; no file is exempt.
"""
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parent.parent
H = "/ho" + "me/"
USER = re.compile("jvc" + "0n")
KEY = re.compile("sk-" + r"ant-[a-z]+[0-9]*-[A-Za-z0-9_-]{20,}")
PATHCH = "A-Za-z0-9_./-"
HOME = re.compile(re.escape(H) + r"[A-Za-z0-9_-]+[" + PATHCH + "]*")
GLUED = re.compile("[" + PATHCH + "]")
GUEST_LOOKUPS = {H + "CLAUDE.md", H + "CLAUDE.local.md", H + "AGENTS.md",
                 H + "claude/.claude/remote/.oauth_token", H + "claude/.claude/remote/.session_ingress_token"}


def in_run_observations(path):
    """experiments/<experiment>/results/<result>/<run>-out/zdi/<...>: a file a run exported, committed with its result"""
    parts = PurePosixPath(path).parts
    return len(parts) > 6 and parts[0] == "experiments" and parts[2] == "results" and \
        parts[4].endswith("-out") and parts[5] == "zdi"


def findings(path, text):
    """[(line number, what)] for one file's text"""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for pattern, what in ((USER, "the maintainer's user name"), (KEY, "an API-key-shaped string")):
            if pattern.search(line):
                out.append((n, what))
        for m in HOME.finditer(line):
            token = m.group(0).rstrip(".")   # a sentence's full stop is not part of the path
            glued = m.start() > 0 and GLUED.match(line[m.start() - 1])
            again = token.find(H, 1) != -1   # a second home prefix inside: a dev path walking up into another home
            if not again and (token == H + "dev" or token.startswith(H + "dev/")):
                continue
            if not again and not glued and in_run_observations(path) and token in GUEST_LOOKUPS:
                continue
            out.append((n, f"a home path {token[:60]}"))
    return out


def tracked(repo):
    """(path, content bytes) of every entry in git's index: a symlink's content is its target string"""
    listing = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "-s"], capture_output=True, check=True).stdout
    entries = []
    for item in listing.split(b"\0"):
        if not item:
            continue
        meta, name = item.split(b"\t", 1)
        mode, sha = meta.split()[:2]
        if mode != b"160000":   # a submodule has no content here
            entries.append((os.fsdecode(name), sha.decode()))
    if not entries:
        return []
    batch = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"], input=b"".join(s.encode() + b"\n" for _, s in entries),
                           capture_output=True, check=True).stdout
    out, pos = [], 0
    for name, _ in entries:
        header_end = batch.index(b"\n", pos)
        size = int(batch[pos:header_end].split()[2])
        out.append((name, batch[header_end + 1:header_end + 1 + size]))
        pos = header_end + 1 + size + 1
    return out


def main(repo=REPO):
    bad = 0
    for name, data in tracked(repo):
        for n, what in findings(name, data.decode("utf-8", "replace")):
            print(f"{name}:{n}: {what}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
