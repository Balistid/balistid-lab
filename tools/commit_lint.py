#!/usr/bin/env python3
# Existing tool: commitlint (https://commitlint.js.org): bans attribution lines only through a plugin of our own, and adds Node to CI.
"""ENGINEERING.md rule 8: every commit message is Conventional Commits with an `Agent:` trailer and no attribution;
a commit whose author is the balistid-bot app may leave the trailer out, its author names the agent.

  python3 -I tools/commit_lint.py --range BASE..HEAD        (CI, pull requests only)
  python3 -I tools/commit_lint.py --message-file PATH       (githooks/commit-msg)

A message passes when its subject is `type(scope): text` with a type from TYPES, at most 72 characters; its second
line is blank; exactly one line starts with `agent:` in any case, it reads `Agent: <maintainer>` or
`Agent: <claude|codex>/<model>`, and it is the last non-empty line; and no line carries Co-Authored-By,
"Generated with", the robot emoji, Claude-Session: or claude.ai/code in any case (zero-width characters and unicode
dashes are normalised first). The `Agent:` line follows a blank line, so git parses it as a trailer. --range also
fails on merge commits (rebase merges only) and on an author or committer that is not a GitHub noreply address, as
in Blue, and on an empty range; --message-file drops lines starting with '#' and everything from git's scissors line
on, as git does, and checks only the attribution in git's own merge, fixup, squash and amend messages. Exit 1 with
one line per problem naming the commit, 2 when git fails. The bot's exemption needs the author, which only --range
reads, so the hook still asks every message for its trailer.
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
FORBIDDEN = re.compile(r"co[\s_-]*authored[\s_-]*by|generated\s+with|generated\s+by\s+(claude|codex|chatgpt|openai|anthropic)"
                       r"|\U0001F916|claude[\s_-]*session\s*:|claude\.ai/code", re.IGNORECASE)
INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"))
INVISIBLE.update(dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"), "-"))
# The identities a commit may carry: GitHub's private noreply addresses and its own committer (as in Blue).
IDENTITY = re.compile(r"^([0-9]+\+[A-Za-z0-9-]+(\[bot\])?@users\.noreply\.github\.com|noreply@github\.com)$")
SCISSORS = "# ------------------------ >8 ------------------------"
# git writes these subjects itself; CI rejects merges, and fixups are squashed before a pull request
GIT_OWN = re.compile(r'^(Merge (branch|remote-tracking branch|commit|pull request|tag) |fixup! |squash! |amend! )')
REVERT = re.compile(r'^Revert ".+"$')
BOT_AUTHOR = "336260019+balistid-bot[bot]@users.noreply.github.com"   # the GitHub app, author of the commits it pushes


def lint(message, agent_required=True):
    """[problem] for one commit message; without agent_required a message may have no Agent line, never a bad one"""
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
    errors += attribution(lines)
    agents = [line for line in lines if AGENT_LIKE.match(line)]
    if not agents and not agent_required:
        pass
    elif len(agents) != 1:
        errors.append(f"expected exactly one 'Agent:' line, found {len(agents)}")
    elif not AGENT.match(agents[0]):
        errors.append(f"malformed {agents[0][:80]!r}; use 'Agent: <claude|codex>/<model>' or the maintainer's name")
    elif [line for line in lines if line.strip()][-1] != agents[0]:
        errors.append("'Agent:' is not the last non-empty line")
    elif lines[lines.index(agents[0]) - 1].strip():
        errors.append("'Agent:' does not follow a blank line, so git does not parse it as a trailer")
    return errors


def attribution(lines):
    errors = []
    for n, line in enumerate(lines, 1):
        m = FORBIDDEN.search(line.translate(INVISIBLE))
        if m:
            errors.append(f"forbidden attribution on line {n} ({m.group(0)})")
    return errors


def message_from_file(path):
    kept = []
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        if line == SCISSORS:
            break
        if not line.startswith("#"):
            kept.append(line)
    return "\n".join(kept)


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def commits(repo, rev_range):
    """[(sha, problems)] of every commit in the range, merges included, oldest first"""
    found = []
    for sha in git(repo, "rev-list", "--reverse", "--end-of-options", rev_range, "--").decode().split():
        header, _, message = git(repo, "cat-file", "commit", sha).decode("utf-8", "replace").partition("\n\n")
        errors, parents = [], 0
        for line in header.splitlines():
            role = line.split(" ", 1)[0]
            parents += role == "parent"
            if role in ("author", "committer"):
                email = re.search(r"<([^>]*)>", line)
                if not (email and IDENTITY.match(email.group(1))):
                    errors.append(f"{role} email is not a GitHub noreply address")
        # only the header line git reads as the author: splitlines() also splits at \f or U+2028 inside another line
        author = re.search(r"<([^>]*)>", next((l for l in header.split("\n") if l.startswith("author ")), ""))
        bot = author is not None and author.group(1) == BOT_AUTHOR
        if parents > 1:
            errors.append("merge commits are not allowed (rebase merges only)")
        found.append((sha, errors + lint(message, agent_required=not bot)))
    return found


def main(argv=None, repo=REPO):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--range", dest="rev_range")
    mode.add_argument("--message-file", type=Path)
    args = parser.parse_args(argv)
    if args.message_file:
        message = message_from_file(args.message_file)
        own = GIT_OWN.match(message.lstrip("\n"))
        problems = [("message", e) for e in (attribution(message.split("\n")) if own else lint(message))]
    else:
        try:
            found = commits(repo, args.rev_range)
        except subprocess.CalledProcessError as e:
            print(f"commit-lint: git failed: {e.stderr.decode('utf-8', 'replace').strip()}")
            return 2
        if not found:
            problems = [(args.rev_range, "no commit in the range")]
        else:
            problems = [(sha[:12], e) for sha, errors in found for e in errors]
    for where, problem in problems:
        print(f"commit-lint: {where}: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
