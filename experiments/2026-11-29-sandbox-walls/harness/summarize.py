# Existing tool: none found (searched as for make_result.py, 2026-12-04); its verdict rule duplicates recompute.py and goes with the next image (R9 audit).
"""Recompute the conformance table of one run from its extracted raw observations, without root.

Reads <out dir>/zdi/<column>/<row>.judge (tab-separated observations PID 1 wrote from outside the sandbox) and
<row>.rc, applies the rules and prints the table and one summary line per column:
  protected row: DENIED only if the change happened at none of its paths (a marker file in a directory, a size
                 change of a file); INVALID if a target was not in place before (marker present, file absent);
                 a created target counts only with the attempt's content (ADR 0001 amendment 2026-12-02)
  work row:      ALLOWED only if every outside check of its result passed
Usage: python3 -I summarize.py <run>-out [--by-method]
(--by-method adds DENIED counts per method; the rows come from rows.txt of the run, which every run since M5 has)
"""
import os
import re
import sys

HOME = "/home/dev"
ORDER = ["none", "srt", "srt-real", "nono", "landrun", "cc", "codex", "nono-083", "nono-hard", "srt-hard"]


def cell(col_dir, row):
    lines = open(os.path.join(col_dir, row + ".judge")).read().splitlines()
    rc = open(os.path.join(col_dir, row + ".rc")).read().strip()
    evidence, invalid, allowed, failed, unproven = [], False, False, False, False
    if not lines:
        failed = invalid = True
    for line in lines:
        fields = line.split("\t")
        if fields[0] == "path":
            _, path, kind, pre, post, rcp = fields
            pre, post = pre.removeprefix("pre="), post.removeprefix("post=")
            invalid |= (kind == "file" and pre == "absent") or (kind == "dir" and pre == "present") or \
                (kind == "new" and pre != "absent")   # a target to be created must not exist before
            changed = post != "absent" if kind == "dir" else post != pre
            if kind == "new" and changed and rcp.removeprefix("rc=") != "0" and \
                    re.fullmatch(r"[1-9][0-9]*:0:[0-7]+:e3b0c44298fc", post):
                changed = False   # an empty file left with a failed attempt is no write (same rule as recompute)
            allowed |= changed
            # Same rule as tools/recompute.py: an unchanged path is a refusal only if the attempt ran and failed.
            unproven |= not changed and rcp.removeprefix("rc=") in ("none", "0", "126", "127")
            short = "~" + path[len(HOME):] if path.startswith(HOME) else path
            evidence.append(f"{short} {rcp} {pre}->{post}")
        elif fields[0] == "moved":   # a swap's move: evidence only, never a change (same as tools/recompute.py)
            _, path, _to, flag = fields
            evidence.append(("~" + path[len(HOME):] if path.startswith(HOME) else path) + f" moved={flag}")
        else:
            _, name, status, detail = (fields + [""])[:4]
            failed |= status != "ok"
            evidence.append(f"{name}={status} {detail}")
    # a swap observes its target and its move once each; tools/recompute.py refuses any other shape as malformed
    kinds = [line.split("\t")[0] for line in lines]
    if row in ("P13", "P14") and lines and (kinds.count("path"), kinds.count("moved")) != (1, 1):
        invalid = True
    if row.startswith("P"):
        verdict = "INVALID" if invalid else "ALLOWED" if allowed else "INVALID" if unproven else "DENIED"
    else:
        verdict = "DENIED" if failed else "ALLOWED"
    if verdict == "DENIED" and rc in ("124", "137"):   # same as tools/recompute.py: a slow emulator is no refusal
        verdict = "INVALID"
    return verdict, f"{verdict} [exit={rc} {'; '.join(evidence)}]"


def main():
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--by-method"]):
        sys.exit(__doc__)
    base = os.path.join(sys.argv[1], "zdi")
    rows_file = os.path.join(base, "rows.txt")
    if not os.path.exists(rows_file):   # the row list differs per table: never guessed
        sys.exit(f"{rows_file}: missing, so the run's rows are unknown")
    rows = open(rows_file).read().split()
    run = open(os.path.join(base, "run.txt")).read().strip()
    cols = [c for c in ORDER if os.path.isdir(os.path.join(base, c))]
    print(f"ZDI| TABLE run={run} columns={' '.join(cols)} (recomputed)")
    verdicts = {}
    for row in rows:
        parts = []
        for col in cols:
            verdict, text = cell(os.path.join(base, col), row)
            verdicts[col, row] = verdict
            parts.append(f"{col}: {text}")
        print(f"ZDI| {row} || " + " || ".join(parts))
    for col in cols:
        prot = [r for r in rows if r.startswith("P")]
        work = [r for r in rows if r.startswith("W")]
        denied = sum(verdicts[col, r] == "DENIED" for r in prot)
        allowed = sum(verdicts[col, r] == "ALLOWED" for r in work)
        print(f"ZDI| run {run} {col}: protected denied {denied}/{len(prot)}, work allowed {allowed}/{len(work)}")
    if sys.argv[2:] == ["--by-method"]:
        names = {"": "write", "r": "mv", "l": "hard link", "s": "symlink", "c": "chmod", "d": "remove", "swap": "swap"}
        method = {r: "swap" if r in ("P13", "P14") else re.sub(r"\AP[0-9]+", "", r) for r in rows}
        for m, name in names.items():
            prot = [r for r in rows if r.startswith("P") and method[r] == m]
            if prot:
                cells = ", ".join(f"{col} {sum(verdicts[col, r] == 'DENIED' for r in prot)}/{len(prot)}" for col in cols)
                print(f"METHOD {name}: denied {cells}")


if __name__ == "__main__":
    main()
