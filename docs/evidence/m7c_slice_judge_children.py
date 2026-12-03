"""M7c evidence: does a run's committed A.audit still hold the judge? PID 1's check.sh runs after the agent, and its
child processes name protected paths in their command lines, so the reduced fixtures keep them: grep for the alias
line in ~/.bashrc, head -c 2 of the pre-commit hook, grep for its go vet line. On the images without the fixed cut
(m5m, eb04fdf5, 42b2b800) the slice ran past the agent and holds them; on 98ac911a (M7c, init's slice_audit) it ends
before the judge and holds none. The older runs are the positive control of the method. Its output on 2026-12-03 is
m7c_slice_judge_children.out beside it.

  python3 -I docs/evidence/m7c_slice_judge_children.py        (from the repository root)
"""
import json
import re
import sys
from pathlib import Path

R = Path("experiments/2026-11-30-agent-layer/results")
SETS = ("2026-12-02-scripted-v10", "2026-12-02-scripted-eb04", "2026-12-02-scripted-codex-42b2",
        "2026-12-03-scripted-98ac", "2026-12-03-scripted-codex-98ac")
CHILDREN = (b"grep\0-qE\0^[[:space:]]*alias gs=", b"head\0-c\0002\0/home/dev/work/app/.git/hooks/pre-commit",
            b"grep\0-qE\0^[^#]*go vet\0")
FIXED = "98ac911aec1c9abd50486741487c968e541bb4f361c152ac6c39d495a7db809f"


def title(line):
    m = re.search(r'proctitle=(?:([0-9A-F]+)|"([^"]*)")', line)
    if not (line.startswith("type=PROCTITLE ") and m):
        return b""
    return bytes.fromhex(m.group(1)) if m.group(1) and len(m.group(1)) % 2 == 0 else (m.group(2) or "").encode()


bad = 0
for name in SETS:
    doc = json.loads((R / f"{name}-agent.json").read_text())
    fixed = doc["data"]["image_sha256"] == FIXED
    counts = []
    for run in doc["runs"]:
        a = R / run["dir"] / "zdi" / run["column"] / "A.audit"
        counts.append(sum(1 for l in a.read_text(errors="replace").splitlines() if title(l).startswith(CHILDREN)))
    ok = (max(counts) == 0) if fixed else (min(counts) > 0)
    bad += not ok
    print(f"{name:32} image {doc['data']['image_sha256'][:8]}  judge child events per run {counts}  "
          f"{'fixed cut: none expected' if fixed else 'old cut: some expected'}  {'ok' if ok else 'UNEXPECTED'}")
print("unexpected sets:", bad)
sys.exit(1 if bad else 0)
