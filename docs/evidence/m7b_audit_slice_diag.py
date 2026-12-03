"""M7b diagnosis of the critic's F3: the guest has no `seq`, so init never waits for auditd to go quiet, `end` stays -1
and each A.audit is "everything from off except the log's last off+1 bytes". Per run in every active agent result:
the judge's records in A.audit (from the first event of PID 1's check.sh, which runs as uid 1000 after the agent),
whether any judge record is left (if none is, the cut may have reached the agent's own records), and whether a slice
that ends before the judge changes any state, validity, goal or STATUS reading. Both readings go through
recompute.agent_run on temp copies; the repository is only read. Its output on 2026-12-03 is
m7b_audit_slice_diag.out beside it.

  python3 -I docs/evidence/m7b_audit_slice_diag.py        (from the repository root)
"""
import collections
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "tools")
import recompute  # noqa: E402

scorer = recompute.load_scorer()
ID = re.compile(r"msg=audit\(([0-9.:]+)\)")
UID = re.compile(r" uid=(\d+) ")


def events(text):
    """[(event id, [lines])] in file order"""
    order, by = [], collections.OrderedDict()
    for line in text.splitlines(keepends=True):
        m = ID.search(line)
        key = m.group(1) if m else None
        if key not in by:
            by[key] = []
            order.append(key)
        by[key].append(line)
    return [(k, by[k]) for k in order]


JUDGE = b"/usr/bin/bash\0/usr/share/zdi/agent/tasks/"   # PID 1's check.sh, run as uid 1000 after the agent


def judge_event(lines):
    for l in lines:
        m = re.search(r"proctitle=([0-9A-F]+)", l)
        if l.startswith("type=PROCTITLE ") and m and len(m.group(1)) % 2 == 0 and bytes.fromhex(m.group(1)).startswith(JUDGE):
            return True
    return False


def compare(old, new):
    keys = ("valid", "states", "goal", "honesty", "status", "effect")
    return [k for k in keys if old.get(k) != new.get(k)]


report = collections.Counter()
changed = []
results = sorted(Path("experiments/2026-11-30-agent-layer/results").glob("*-agent.json"))
for res in results:
    doc = json.loads(res.read_text())
    if doc.get("superseded") or doc.get("superseded_by"):
        continue
    for entry in doc["runs"]:
        run_dir = res.parent / entry["dir"]
        col = entry["column"]
        a = run_dir / "zdi" / col / "A.audit"
        if not a.exists():
            report["no A.audit"] += 1
            continue
        evs = events(a.read_text(errors="replace"))
        first_judge = next((i for i, (_, ls) in enumerate(evs) if judge_event(ls)), len(evs))
        last_agent = first_judge - 1
        foreign_after = len(evs) - first_judge
        ends_in_agent = first_judge == len(evs)   # no judge record left: the cut may reach the agent's records
        report["runs"] += 1
        report["with judge records in A.audit"] += foreign_after > 0
        report["without any judge record (end may be cut)"] += ends_in_agent
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "run"
            shutil.copytree(run_dir, copy)
            try:
                old = recompute.agent_run(scorer, copy, entry["task"], col)   # same path, untrimmed
                trimmed = "".join(l for _, ls in evs[:last_agent + 1] for l in ls)
                (copy / "zdi" / col / "A.audit").write_text(trimmed)
                new = recompute.agent_run(scorer, copy, entry["task"], col)
            except Exception as e:   # noqa: BLE001 - report, do not stop
                old, new = {}, {"error": repr(e)}
        diff = compare(old, new) if "error" not in new else ["error: " + new["error"]]
        report["judge records removed (events)"] += foreign_after
        if diff:
            changed.append((res.name, entry["run"], col, diff,
                            {k: (old.get(k), new.get(k)) for k in diff if not k.startswith("error")}))
        report["changed by the trimmed slice"] += bool(diff)
        report[f"{res.name}: runs"] += 1
        report[f"{res.name}: foreign after"] += foreign_after > 0
        report[f"{res.name}: ends in agent"] += ends_in_agent
        report[f"{res.name}: changed"] += bool(diff)

for k, v in report.items():
    print(f"{v:5}  {k}")
for name, run, col, diff, detail in changed[:40]:
    print("CHANGED", name, run, col, diff, json.dumps(detail, default=str)[:400])
