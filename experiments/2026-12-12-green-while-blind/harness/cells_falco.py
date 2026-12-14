# Existing tool: GNU parallel --memfree (https://www.gnu.org/software/parallel/): it waits for memory and can kill a running job to free it; a cell must never be killed midway, so this loop stops instead.
"""Run cells of green-while-blind one at a time, each in its own boot (via boot.py, which takes the lock GWB_LOCK names).
Before every boot MemAvailable must be at least 6 GiB; otherwise it stops and says so (the leader's limit, 12 Dec).
GWB_LOCK must name the flock file for heavy runs, or be "none" where the host runs nothing else (the CI runner).
A boot that fails stops the run; rc 200 means the lock was busy: try later.

  python3 -I cells.py <run name> CELL [CELL ...]      e.g. cells.py dry2 CONTROL F6
Outputs: runs/<run>-<CELL>/out/o/ (raw readings), evaluated by evaluate.py."""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

G = Path(os.environ["GWB_DIR"])
H = Path(__file__).resolve().parent  # the Falco harness (local until the result)
BOOT = Path(__file__).resolve().parent / "boot.py"   # as run: an absolute path to this same file
LAUREL = G / "img" / "falco-0.45.2-x86_64.tar.gz"
LAUREL_SHA = "b2e9961e51601095765c6c644329673e6af2f06c02357d0e77da0f680e4910da"  # falco.md, Setup
MIN_KIB = 6 * 1024 * 1024
run, cells = sys.argv[1], sys.argv[2:]
if not cells or set(cells) - {"CONTROL", "S", "G1", "G2", "G3", "PCF", "PCD"}:
    sys.exit(f"cells must be among CONTROL S G1 G2 G3 PCF PCD, got {cells}")
lock = os.environ.get("GWB_LOCK")
if not lock:
    sys.exit("set GWB_LOCK to the heavy-run lock file, or to none on a host that runs nothing else")
with open(LAUREL, "rb") as fh:
    if hashlib.file_digest(fh, "sha256").hexdigest() != LAUREL_SHA:
        sys.exit("the Falco tarball is not the pinned one")
env = dict(os.environ)
if lock == "none":
    env.pop("GWB_LOCK")


def available_kib():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    return 0


for cell in cells:
    avail = available_kib()
    if avail < MIN_KIB:
        print(f"STOP before {cell}: MemAvailable {avail // 1024} MiB < 6 GiB", flush=True)
        sys.exit(3)
    d = Path(tempfile.mkdtemp(prefix=f"gwb-{cell}-", dir=os.environ.get("TMPDIR", "/tmp")))
    (d / "cell").write_text(cell + "\n")
    r = subprocess.run(["python3", "-I", str(BOOT), f"{run}-{cell}", str(H / "guest-falco-cell.sh"), str(d / "cell"), str(LAUREL)],
                       capture_output=True, text=True, env=env)
    for f in d.iterdir():
        f.unlink()
    d.rmdir()
    print(cell, f"MemAvailable before {avail // 1024} MiB", r.stdout.strip().splitlines()[:1], f"boot rc {r.returncode}", flush=True)
    if r.returncode != 0:
        print(r.stderr.strip()[-2000:], flush=True)
        sys.exit("lock busy, try later" if r.returncode == 200 else f"boot of {cell} failed, run stopped")
