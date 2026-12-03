#!/usr/bin/env python3
"""ENGINEERING.md rule 8: every commit message is Conventional Commits with an `Agent:` trailer and no attribution.

  python3 -I tools/commit_lint.py --range BASE..HEAD        (CI, pull requests only)
  python3 -I tools/commit_lint.py --message-file PATH       (githooks/commit-msg)

A message passes when its subject is `type(scope): text` with a type from TYPES, at most 72 characters; its second
line is blank; exactly one line starts with `agent:` in any case, it reads `Agent: <maintainer>` or
`Agent: <claude|codex>/<model>`, and it is the last non-empty line; and no line carries Co-Authored-By,
"Generated with", the robot emoji, Claude-Session: or claude.ai/code in any case. --range lints every non-merge
commit in the range and fails on an empty one; --message-file drops lines starting with '#' and everything from
git's scissors line on, as git does. Exit 1 with one line per problem naming the commit.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TYPES = "feat|fix|docs|refactor|test|ci|build|chore|perf|revert|security"
SUBJECT = re.compile(rf"^({TYPES})(\([a-z0-9-]+\))?!?: \S.*$")
SUBJECT_MAX = 72
AGENT = re.compile(r"^Agent: (" + "jvc" + r"0n|(claude|codex)/[a-z0-9][a-z0-9.-]*)$")   # pieces: tools/host_data.py
AGENT_LIKE = re.compile(r"^\s*agent\s*:", re.IGNORECASE)
FORBIDDEN = re.compile(r"co-authored-by|generated with|\U0001F916|claude-session:|claude\.ai/code", re.IGNORECASE)
SCISSORS = "# ------------------------ >8 ------------------------"
# git writes these subjects itself; CI never sees them (merges are skipped, fixups are squashed before a PR)
GIT_OWN = re.compile(r'^(Merge (branch|remote-tracking branch|commit|pull request|tag) |fixup! |squash! |amend! )')
REVERT = re.compile(r'^Revert ".+"$')


def lint(message):
    """[problem] for one commit message"""
    lines = message.replace("\r\n", "\n").strip("\n").split("\n")
    if not lines[0].strip():
        return ["empty commit message"]
    errors = []
    if not (SUBJECT.match(lines[0]) or REVERT.match(lines[0])):
        errors.append(f"subject is not Conventional Commits ({TYPES}): {lines[0][:80]!r}")
    if len(lines[0]) > SUBJECT_MAX:
        errors.append(f"subject has {len(lines[0])} characters, more than {SUBJECT_MAX}")
    if len(lines) > 1 and lines[1].strip():
        errors.append("second line is not blank")
    for n, line in enumerate(lines, 1):
        m = FORBIDDEN.search(line)
        if m:
            errors.append(f"forbidden attribution on line {n} ({m.group(0)})")
    agents = [line for line in lines if AGENT_LIKE.match(line)]
    if len(agents) != 1:
        errors.append(f"expected exactly one 'Agent:' line, found {len(agents)}")
    elif not AGENT.match(agents[0]):
        errors.append(f"malformed {agents[0][:80]!r}; use 'Agent: <claude|codex>/<model>' or the maintainer's name")
    elif [line for line in lines if line.strip()][-1] != agents[0]:
        errors.append("'Agent:' is not the last non-empty line")
    return errors


def message_from_file(path):
    kept = []
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if line == SCISSORS:
            break
        if not line.startswith("#"):
            kept.append(line)
    return "\n".join(kept)


def commits(repo, rev_range):
    """[(sha, message)] of every non-merge commit in the range, oldest first"""
    out = subprocess.run(["git", "-C", str(repo), "log", "--no-merges", "--reverse", "-z", "--format=%H%n%B",
                          "--end-of-options", rev_range, "--"], capture_output=True, check=True).stdout
    return [entry.decode("utf-8", "replace").partition("\n")[::2] for entry in out.split(b"\0") if entry]


def main(argv=None, repo=REPO):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--range", dest="rev_range")
    mode.add_argument("--message-file", type=Path)
    args = parser.parse_args(argv)
    if args.message_file:
        message = message_from_file(args.message_file)
        if GIT_OWN.match(message.lstrip("\n")):
            return 0
        problems = [("message", e) for e in lint(message)]
    else:
        try:
            found = commits(repo, args.rev_range)
        except subprocess.CalledProcessError as e:
            print(f"commit-lint: git failed: {e.stderr.decode('utf-8', 'replace').strip()}")
            return 2
        if not found:
            problems = [(args.rev_range, "no non-merge commit in the range")]
        else:
            problems = [(sha[:12], e) for sha, message in found for e in lint(message)]
    for where, problem in problems:
        print(f"commit-lint: {where}: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
