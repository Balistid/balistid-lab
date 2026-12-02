#!/usr/bin/env python3
"""ENGINEERING.md rule 3: no host data or keys in the repository. CI runs this on every tracked text file.

  python3 -I tools/host_data.py

Fails (exit 1, one line per finding) on the maintainer's user name and on an API-key-shaped string anywhere, and on a
/home/<name> path unless it is
- under /home/dev, the guest's generic home, anywhere; or
- one of the five paths Claude Code 2.1.332 looks up inside the guest, and only in a run's exported observations
  (a file under experiments/<experiment>/results/.../zdi/). A registered result keeps those files unreduced, because
  the run ledger's evidence digest covers every one of them byte for byte.
The patterns are assembled from pieces so this file does not match itself; no file is exempt.
"""
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parent.parent
H = "/ho" + "me/"
USER = re.compile("jvc" + "0n")
KEY = re.compile("sk-" + r"ant-[a-z]+[0-9]*-[A-Za-z0-9_-]{20,}")
HOME = re.compile(re.escape(H) + r"[A-Za-z0-9_-]+[A-Za-z0-9_./-]*")
GUEST_LOOKUPS = {H + "CLAUDE.md", H + "CLAUDE.local.md", H + "AGENTS.md",
                 H + "claude/.claude/remote/.oauth_token", H + "claude/.claude/remote/.session_ingress_token"}


def in_run_observations(path):
    """experiments/<experiment>/results/.../zdi/... : files a run exported, as committed with its result"""
    parts = PurePosixPath(path).parts
    return len(parts) > 4 and parts[0] == "experiments" and parts[2] == "results" and "zdi" in parts[3:-1]


def findings(path, text):
    """[(line number, what)] for one file's text"""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        for pattern, what in ((USER, "the maintainer's user name"), (KEY, "an API-key-shaped string")):
            if pattern.search(line):
                out.append((n, what))
        for m in HOME.finditer(line):
            token = m.group(0)
            if token == H + "dev" or token.startswith(H + "dev/"):
                continue
            if in_run_observations(path) and token in GUEST_LOOKUPS:
                continue
            out.append((n, f"a home path {token[:60]}"))
    return out


def main():
    files = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], capture_output=True, check=True).stdout
    bad = 0
    for name in files.decode().split("\0"):
        if not name:
            continue
        data = (REPO / name).read_bytes() if (REPO / name).is_file() else b""
        if b"\0" in data:   # binary, as git grep -I skips it
            continue
        for n, what in findings(name, data.decode("utf-8", "replace")):
            print(f"{name}:{n}: {what}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
