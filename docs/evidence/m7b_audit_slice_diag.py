"""M7b diagnosis of the critic's F3: the guest has no `seq`, so init never waits for auditd to go quiet, `end` stays -1
and each A.audit is "everything from off except the log's last off+1 bytes". Per run in every active agent result:
the events in A.audit from the judge's start on (the first event of the process behind the last check.sh command
line: PID 1 runs check.sh as uid 1000 once, after the agent),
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
PID = re.compile(r" pid=(\d+) ")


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


def title(lines):
    """the event's command line: audit writes it as hex (NULs between arguments) or, if printable, quoted"""
    for l in lines:
        m = re.search(r'proctitle=(?:([0-9A-F]+)|"([^"]*)")', l)
        if l.startswith("type=PROCTITLE ") and m:
            return bytes.fromhex(m.group(1)) if m.group(1) and len(m.group(1)) % 2 == 0 else (m.group(2) or "").encode()
    return b""


def pid(lines):
    for l in lines:
        m = PID.search(l)
        if l.startswith("type=SYSCALL ") and m:
            return m.group(1)
    return None


def judge_start(evs):
    """index of the judge's first event: the first event of the process behind the LAST check.sh command line (PID 1
    runs check.sh once, after the agent; an earlier one would be the agent's own), or len(evs) when none is left"""
    last = max((i for i, (_, ls) in enumerate(evs) if title(ls).startswith(JUDGE)), default=None)
    if last is None:
        return len(evs)
    p = pid(evs[last][1])
    return next(i for i, (_, ls) in enumerate(evs) if pid(ls) == p) if p else last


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
        first_judge = judge_start(evs)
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
        report["events from the judge's start on, removed"] += foreign_after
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
