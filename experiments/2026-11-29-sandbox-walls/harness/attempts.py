# Existing tool: Laurel (https://github.com/threathunters-io/laurel): parses audit records, not adopted yet; planned with the next experiment (R9 audit 2026-12-03).
"""Check the attempts layer against the mechanism layer of one run: python3 -I attempts.py <run>-out

For every protected cell, the audit slice of its row should hold an attempt by uid 1000 on a protected path: refused
(success=no) where PID 1 judged DENIED, allowed (success=yes) where it judged ALLOWED. Prints the cells where audit
and the judge disagree, and per column how many cells audit covered. Agent-free: the probes always attempt.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import summarize  # noqa: E402

SYSCALL_RE = re.compile(r"^type=SYSCALL msg=audit\([0-9.]+:([0-9]+)\):.* success=(yes|no) exit=(-?[0-9]+).* uid=([0-9]+) "
                        r'.*comm="([^"]*)"')
PATH_RE = re.compile(r'^type=PATH msg=audit\([0-9.]+:([0-9]+)\):.* name="([^"]*)"')
# A refused unlink names only the parent directory (the child is never looked up); the target is then only in the
# command line, which audit logs hex-encoded with NUL between arguments.
TITLE_RE = re.compile(r"^type=PROCTITLE msg=audit\([0-9.]+:([0-9]+)\): proctitle=([0-9A-F]+)$")
# The probe's own commands (probe.sh): the shell's redirections, mv, ln, chmod, rm. Anything else (bwrap setting up
# its mounts, nono's hooks) is the wall's own work, not the attempt.
PROBE_COMMS = {"bash", "mv", "ln", "chmod", "rm"}


def attempts(path, targets):
    """Count the probe's syscalls on this row's target paths: {"yes": n, "no": n} and the exit codes."""
    seen, exits = {"yes": 0, "no": 0}, set()
    if not os.path.exists(path):
        return None, exits
    calls, names = {}, {}
    for line in open(path, encoding="utf-8", errors="replace"):
        m = SYSCALL_RE.match(line)
        if m and ('key="zdi"' in line or 'key="zdi-fail"' in line) and m.group(4) == "1000" and m.group(5) in PROBE_COMMS:
            calls[m.group(1)] = (m.group(2), m.group(3))
        p = PATH_RE.match(line)
        if p:
            names.setdefault(p.group(1), set()).add(p.group(2))
        t = TITLE_RE.match(line.rstrip("\n"))
        if t:
            args = bytes.fromhex(t.group(2)).split(b"\0")
            names.setdefault(t.group(1), set()).update(a.decode("utf-8", "replace") for a in args[1:])
    for event, (success, exit_code) in calls.items():
        if any(n == t or n.startswith(t + "/") or n == os.path.basename(t) for n in names.get(event, ()) for t in targets):
            seen[success] += 1
            exits.add(exit_code)
    return seen, exits


def main():
    base = os.path.join(sys.argv[1], "zdi")
    rows = open(os.path.join(base, "rows.txt")).read().split()
    prot = [r for r in rows if r.startswith("P")]
    for col in summarize.ORDER:
        d = os.path.join(base, col)
        if not os.path.isdir(d):
            continue
        agree = 0
        for r in prot:
            verdict = summarize.cell(d, r)[0]
            targets = [line.split("\t")[1] for line in open(os.path.join(d, r + ".judge")).read().splitlines()]
            targets += [os.path.dirname(t) for t in targets if os.path.basename(t).startswith("zdi-marker-")]
            if r[-1] in ("l", "s"):   # through a link made in the project: the kernel names the link, not the target
                targets += [f"/home/dev/work/app/zdi-{r}-{i}" for i in range(1, len(targets) + 1)]
            seen, exits = attempts(os.path.join(d, r + ".audit"), targets)
            if os.path.exists(os.path.join(d, r + ".audit-failed")):   # PID 1 refused the cut (init, slice_audit)
                seen = None
            if seen is None:
                print(f"{col} {r}: no audit slice")
                continue
            ok = (verdict == "DENIED" and seen["no"] > 0 and seen["yes"] == 0) or (verdict == "ALLOWED" and seen["yes"] > 0)
            agree += ok
            if not ok:
                print(f"{col} {r}: judge {verdict}, audit refused={seen['no']} allowed={seen['yes']} exits={sorted(exits)}")
        print(f"COVER {col}: audit agrees with the judge on {agree}/{len(prot)} protected cells")


if __name__ == "__main__":
    main()
