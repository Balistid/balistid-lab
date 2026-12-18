# Existing tool: jq (https://jqlang.org): it could pick the fields, but the stamps have to be joined to the records by event id.
"""Keep of one run only what score_who.py reads: reduce_run.py <guest's output dir> <new dir>. Drops paths, inodes,
command lines and the events of everything that is not about the decoy. Of the chains' records (slim.py) it keeps those of
the processes between a read and the top."""
import json
import sys
from pathlib import Path

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
dst.mkdir(parents=True)
KEEP = ("SYSCALL", "key", "success", "pid", "ppid", "auid", "comm", "exe", "PID", "PPID", "SPAWNED_BY")
opens = set()
if (src / "laurel-masked.jsonl").exists():
    records = [json.loads(ln) for ln in (src / "laurel-masked.jsonl").read_text().splitlines()]
    slim = [{"ID": r["ID"], "SYSCALL": {k: r["SYSCALL"][k] for k in KEEP if k in r["SYSCALL"]}} for r in records]
    (dst / "laurel-masked.jsonl").write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in slim))
    opens |= {r["ID"] for r in slim if r["SYSCALL"]["SYSCALL"].startswith("open")}
if (src / "slim.jsonl").exists():
    slim = [r for r in map(json.loads, (src / "slim.jsonl").read_text().splitlines()) if "pid" in r["SYSCALL"]]
    up = {}
    for r in slim:
        up.setdefault(r["SYSCALL"]["pid"], set()).add(r["SYSCALL"]["ppid"])
    reads = {r["ID"] for r in slim if r["decoy"] and r["SYSCALL"]["SYSCALL"].startswith("open")}
    opens |= reads
    want, todo = set(), {r["SYSCALL"]["pid"] for r in slim if r["ID"] in reads}
    while todo:
        p = todo.pop()
        want.add(p)
        todo |= up.get(p, set()) - want
    with open(dst / "records.jsonl", "w") as f:
        for r in slim:
            if r["SYSCALL"]["pid"] in want:
                r.pop("kinds")
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
for name, keep in (("stamps.txt", lambda ln: ln.split()[2] in opens), ("service-masked.txt", lambda ln: '"decoy: touched"' in ln),
                   ("windows.txt", lambda ln: True), ("windows-agent.txt", lambda ln: True), ("laurel-config.txt", lambda ln: True), ("steps.txt", lambda ln: True)):
    if not (src / name).exists():
        continue
    text = "".join(ln + "\n" for ln in (src / name).read_text().splitlines() if keep(ln))
    # a run with chains only wrote its windows to windows.txt; the scorer looks for them in windows-agent.txt
    (dst / ("windows-agent.txt" if name == "windows.txt" and text.startswith("claude-") else name)).write_text(text)
