#!/usr/bin/env python3
# Existing tool: gitleaks (https://github.com/gitleaks/gitleaks): decodes only long printable hex (--max-decode-depth), not
# NUL-separated proctitles or short fields, and cannot tie a guest lookup to its failed open (checked 2026-12-04).
"""ENGINEERING.md rule 3: no host data or keys in the repository. CI runs this over every file in git's index.

  python3 -I tools/host_data.py

Reads each tracked file's content as git stores it (a symlink's target string too; no file is skipped as binary) and
fails (exit 1, one line per finding) on the maintainer's user name and on an API-key-shaped string anywhere, and on a
/home/<name> path, also spelled with empty, dot or dot-dot parts after the home prefix, unless it is
- a path that, walked part by part, never names a directory directly in /home other than dev, the guest's generic
  home, and has no second home prefix inside it: going from dev up and into another home is a finding, and so is
  passing through another home on the way back to dev; or
- exactly one of the five paths Claude Code 2.1.332 looks up inside the guest, standing on its own (no path
  character before it; after it the end, or a space, quote or backslash in plain text, a space in a decoded
  field), and only in a run's exported observations:
  experiments/<experiment>/results/<result>/<run>-out/zdi/... A registered result keeps those files unreduced,
  because the run ledger's evidence digest covers every one of them byte for byte; or
- exactly the package.json directly in the guest's /home (GUEST_MISSES), there too, and only as the name of an
  audit PATH record of nametype UNKNOWN whose event's SYSCALL record is a failed openat (syscall=257, x86_64,
  success=no): node looking for a package scope while it walks up from the guest's project (an agent ran
  `node -e 'require("./.claude/settings.json")'` in the Codex runs of M6). A file that opened, a create, a rename
  or any other syscall on that path is still a finding.
An OpenAI key shape (sk-proj-, sk-svcacct-, sk-admin-, sk-None-, and the older sk- with 32 or more letters and
digits), an OpenRouter key (sk-or-v1-) and any other sk- key with up to three dashed parts before a tail of 24 or
more key characters holding a letter and a digit count as a key as well as an Anthropic one. No key shape needs a boundary before it: a key after a JSON
escape (backslash n), a URL escape or a word is still a finding, and a word that happens to end in sk- is a false alarm the
gate accepts.
An audit record writes a string it cannot quote (a space, the NULs between a command's arguments) as uppercase hex.
The gate decodes those fields (proctitle, comm, exe, cwd, name, path, cmd, data, ocomm, and every aN or aN[i]
except a SYSCALL record's register values), with or without a node= or dmesg prefix before type=, and checks the
text for the user name, a key shape and a home path, with no exception but /home/dev, the five lookup paths above
standing on their own in a run's exported observations (a command line can name them), and one cut: audit stops a
proctitle at 128 bytes, so a proctitle of exactly that length that ends in the guest home cut after its d or de
(CUT_DEV) passes. A long EXECVE argument split into aN[0], aN[1] is checked chunk by chunk, not joined.
The patterns are assembled from pieces so this file does not match itself; no file is exempt.
The gate reads text as written: a path a shell would assemble from quoted pieces, or JSON would unescape, is not
modelled (the critic's F3 and F4 on 2d2ef00 are its residuals).
"""
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parent.parent
H = "/ho" + "me/"
USER = re.compile("jvc" + "0n")
KEY = re.compile("sk-" + r"(?:(?:ant-[a-z]+[0-9]*|proj|svcacct|admin|None)-[A-Za-z0-9_-]{20,}|or-v1-[A-Za-z0-9]{20,}"
                 r"|[A-Za-z0-9]{32,}"
                 # any other dashed sk- key: up to 3 dashed parts, then a random tail with a letter and a digit
                 r"|(?:[A-Za-z0-9]+-){1,3}(?=[A-Za-z_-]*[0-9])(?=[0-9_-]*[A-Za-z])[A-Za-z0-9_-]{24,})")
PATHCH = "A-Za-z0-9_./-"
HOME = re.compile(re.escape(H) + r"(?:\.{0,2}/)*[A-Za-z0-9_-][" + PATHCH + "]*")   # empty and dot parts too
GLUED = re.compile("[" + PATHCH + "]")
GUEST_LOOKUPS = {H + "CLAUDE.md", H + "CLAUDE.local.md", H + "AGENTS.md",
                 H + "claude/.claude/remote/.oauth_token", H + "claude/.claude/remote/.session_ingress_token"}
GUEST_MISSES = {H + "package.json"}   # passes only as a failed open's PATH name (failed_events)
HEX_FIELD = re.compile(r"(?<= )(proctitle|comm|exe|cwd|name|path|cmd|data|ocomm|a[0-9]+(?:\[[0-9]+\])?)"
                       r"=((?:[0-9A-F]{2})+)(?= |$)")
AUDIT_RECORD = re.compile(r"(?:^|\s)type=[A-Z_0-9]+ ")
SYSCALL_RECORD = re.compile(r"(?:^|\s)type=(?:SYSCALL|1300) ")
PROCTITLE_MAX = 128                   # audit cuts a proctitle record at this many bytes
CUT_DEV = {H + "d", H + "de"}         # the guest's home, cut by that limit


def into_another_home(token):
    """whether a home path, walked part by part from the home prefix, names a directory in /home other than dev"""
    where = ["home"]
    for part in token[len(H):].split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if where:
                where.pop()
            continue
        where.append(part)
        if where == ["home", part] and part != "dev":
            return True
    return False


def accepted(text, m, observations, ends):
    """whether one home-path match may stay: no second home prefix inside and never into another home; or, in a
    run's exported observations, exactly a guest lookup with no path character before it and the text's end or
    one of `ends` after it"""
    token = m.group(0).rstrip(".")   # a sentence's full stop is not part of the path
    if token.find(H, 1) != -1:       # a second home prefix inside: a dev path walking up into another home
        return False
    if not into_another_home(token):
        return True
    alone = not (m.start() > 0 and GLUED.match(text[m.start() - 1])) and (m.end() == len(text) or text[m.end()] in ends)
    return observations and alone and token in GUEST_LOOKUPS


def decoded_fields(line):
    """[(key, text, byte length)] of an audit record's hex-encoded string fields; NULs read as spaces"""
    if not AUDIT_RECORD.search(line):
        return []
    syscall = SYSCALL_RECORD.search(line)
    out = []
    for m in HEX_FIELD.finditer(line):
        key, value = m.groups()
        if syscall and key[0] == "a" and key[1:].isdigit():
            continue   # a SYSCALL record's a0..a3 are register values, not strings
        raw = bytes.fromhex(value)
        out.append((key, raw.replace(b"\0", b" ").decode("utf-8", "replace"), len(raw)))
    return out


def decoded_findings(line, observations=False):
    """[what] for the user name, a key shape or a home path inside one line's hex-encoded audit fields"""
    out = []
    for key, plain, size in decoded_fields(line):
        for pattern, what in ((USER, "the maintainer's user name"), (KEY, "an API-key-shaped string")):
            if pattern.search(plain):
                out.append(f"{what} (hex {key})")
        for m in HOME.finditer(plain):
            token = m.group(0).rstrip(".")
            if accepted(plain, m, observations, " "):   # NULs read as spaces: an argument ends at one
                continue
            if key == "proctitle" and size == PROCTITLE_MAX and m.end() == len(plain) and token in CUT_DEV:
                continue
            out.append(f"a home path {token[:60]} (hex {key})")
    return out
AUDIT_ID = re.compile(r"^type=[A-Z_]+ msg=audit\(([0-9]+\.[0-9]+:[0-9]+)\): ")


def failed_events(text):
    """the audit event ids in one file whose SYSCALL record is a failed openat (x86_64 number 257)"""
    out = set()
    for line in text.splitlines():
        m = AUDIT_ID.match(line)
        if m and line.startswith("type=SYSCALL ") and " syscall=257 " in line and " success=no " in line + " ":
            out.add(m.group(1))
    return out


def a_failed_lookup(line, start, token, failed):
    """the token at this position is the name="..." value of an audit PATH record of nametype UNKNOWN, in an event
    whose openat failed; another copy of the token on the same line does not ride along"""
    m = AUDIT_ID.match(line)
    return bool(m) and line.startswith("type=PATH ") and line.startswith(f' name="{token}" ', start - 7) and \
        " nametype=UNKNOWN " in line + " " and m.group(1) in failed


def in_run_observations(path):
    """experiments/<experiment>/results/<result>/<run>-out/zdi/<...>: a file a run exported, committed with its result"""
    parts = PurePosixPath(path).parts
    return len(parts) > 6 and parts[0] == "experiments" and parts[2] == "results" and \
        parts[4].endswith("-out") and parts[5] == "zdi"


def findings(path, text):
    """[(line number, what)] for one file's text"""
    out = []
    failed = None   # computed once per file, only when a guest miss shows up in a run's observations
    for n, line in enumerate(text.splitlines(), 1):
        for pattern, what in ((USER, "the maintainer's user name"), (KEY, "an API-key-shaped string")):
            if pattern.search(line):
                out.append((n, what))
        for m in HOME.finditer(line):
            token = m.group(0).rstrip(".")
            if accepted(line, m, in_run_observations(path), " \"'\\"):   # a word, an audit name="...", a JSON escape
                continue
            glued = m.start() > 0 and GLUED.match(line[m.start() - 1])
            if not glued and in_run_observations(path) and token in GUEST_MISSES:
                failed = failed_events(text) if failed is None else failed
                if a_failed_lookup(line, m.start(), token, failed):
                    continue
            out.append((n, f"a home path {token[:60]}"))
        out.extend((n, what) for what in decoded_findings(line, in_run_observations(path)))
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
