# Existing tool: jq (https://jqlang.org): it drops the byte offset of each line, which the scorer needs.
"""Every Laurel record since <from>, without paths, arguments or names: slim.py <out dir> <from>. One line per record:
byte offset of its line over the kept files, length, id and the fields that say who it was."""
import glob
import json
import os
import re
import sys

out, since = sys.argv[1], float(sys.argv[2])
decoys = [d["path"] for d in json.load(open("/var/lib/balistid-decoy/state.json"))["decoys"]]
KEEP = ("SYSCALL", "key", "success", "pid", "ppid", "uid", "comm", "exe", "PID", "PPID", "SPAWNED_BY")
off = n = 0
with open(out + "/slim.jsonl", "w") as f:
    for log in sorted(glob.glob("/var/log/laurel/audit.log*"), key=os.path.getmtime):
        for ln in open(log, "rb"):
            at, off = off, off + len(ln)
            m = re.search(rb'"ID":"(\d+\.\d+):\d+"', ln)
            if not m or float(m[1]) < since:
                continue
            r = json.loads(ln.decode(errors="replace"))
            sc = r.get("SYSCALL") or {}
            names = [x.get("name") for x in r.get("PATH", []) if isinstance(x, dict)]
            slim = {"at": at, "len": len(ln), "ID": r["ID"], "kinds": sorted(k for k in r if k != "ID"),
                    "decoy": any(x in decoys for x in names), "SYSCALL": {k: sc[k] for k in KEEP if k in sc}}
            t = json.dumps(slim, separators=(",", ":"))
            assert not any(d in t for d in decoys)
            f.write(t + "\n")
            n += 1
print("records", n)
