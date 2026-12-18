# Existing tool: jq (https://jqlang.org): the decoys' names to hide are known only in the VM.
"""Copy the decoy's records and the service's lines out of the VM without names: mask.py <out dir>."""
import glob
import json
import re
import subprocess
import sys

out = sys.argv[1]
paths = [d["path"] for d in json.load(open("/var/lib/balistid-decoy/state.json"))["decoys"]]


def mask(t):
    for n, p in enumerate(paths, 1):
        t = t.replace(p, f"<decoy {n}>").replace(p.rsplit("/", 1)[-1], f"<name {n}>")
    return re.sub("/home/" r"u/[^\"' ]*", "<home path>", t)


t0 = min(float(ln.split()[2]) for ln in open(out + "/windows.txt"))
n = 0
with open(out + "/laurel-masked.jsonl", "w") as f:
    for log in sorted(glob.glob("/var/log/laurel/audit.log*")):
        for ln in open(log, errors="replace"):
            m = re.search(r'"ID":"(\d+\.\d+):\d+"', ln)
            if m and float(m[1]) >= t0 and any(p in ln for p in paths) and '"SYSCALL"' in ln:
                f.write(mask(ln))
                n += 1
j = subprocess.run(["journalctl", "-u", "balistid-decoy", "-b", "-o", "cat", "--no-pager"], capture_output=True, text=True).stdout
open(out + "/service-masked.txt", "w").write(mask(j))
print("records", n, "service lines", j.count("decoy: touched"))
