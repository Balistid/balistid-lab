# Existing tool: Atomic Red Team (https://github.com/redcanaryco/atomic-red-team): runs a technique once, not five kinds of readers on a clock.
"""Five kinds of readers of one decoy, 20 reads each, one a second: reads.py <out dir>. Run as root in the VM.
windows.txt: '<group> <i> <start> <end> <rc>' per read; a record belongs to the read whose window holds its time."""
import json
import subprocess
import sys
import time

N = 20
out = sys.argv[1]
dec = json.load(open("/var/lib/balistid-decoy/state.json"))["decoys"][0]["path"]
win = open(out + "/windows.txt", "w", buffering=1)


def run(group, i, cmd):
    t0 = time.time()
    try:
        rc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=30).returncode
    except subprocess.TimeoutExpired:
        rc = 124
    win.write(f"{group} {i} {t0:.3f} {time.time():.3f} {rc}\n")
    time.sleep(1)


def unit(name, *more):
    return ["systemd-run", "-q", "--collect", f"--unit={name}", "--uid=u", *more]


MAIN, CHILD = f"cat '{dec}' > /dev/null", f"cat '{dec}' > /dev/null; true"
t = time.time()
time.sleep(10)
win.write(f"none 1 {t:.3f} {time.time():.3f} 0\n")  # control: nobody reads, no record may fall here
for i in range(1, N + 1):  # bash execs cat: cat is the unit's main process, its parent is systemd
    run("svc-main", i, unit(f"rdsvc{i}", "--wait") + ["cat", dec])
for i in range(1, N + 1):  # cat is bash's child and both are gone at once
    run("svc-child", i, unit(f"rdkid{i}", "--wait") + ["bash", "-c", CHILD])
for i in range(1, N + 1):  # the same in a scope, as a terminal tab or an agent session runs
    run("scope-child", i, unit(f"rdscp{i}", "--scope") + ["bash", "-c", CHILD])
# an agent: one process that keeps running (python3, in a scope) starts a short shell that reads; then it reads itself
KEEP = """
import subprocess, sys, time
dec, n, f = sys.argv[1], int(sys.argv[2]), sys.stdout
def w(g, i, t0, rc): print(g, i, f"{t0:.3f}", f"{time.time():.3f}", rc, file=f, flush=True); time.sleep(1)
for i in range(1, n + 1):
    t0 = time.time(); w("kept-parent", i, t0, subprocess.run(["bash", "-c", f"cat '{dec}' > /dev/null"]).returncode)
for i in range(1, n + 1):
    t0 = time.time(); open(dec, "rb").read(); w("kept-reader", i, t0, 0)
"""
r = subprocess.run(unit("rdkept", "--scope") + ["python3", "-I", "-c", KEEP, dec, str(N)], capture_output=True, text=True, timeout=300)
win.write(r.stdout)
print("kept rc", r.returncode, "lines", r.stdout.count("\n"))
