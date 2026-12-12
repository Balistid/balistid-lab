"""Run cells of green-while-blind one at a time, each in its own boot (via boot.py, which also takes heavy.lock).
Before every boot MemAvailable must be at least 6 GiB; otherwise it stops and says so (the leader's limit, 12 Dec).

  python3 -I cells.py <run name> CELL [CELL ...]      e.g. cells.py dry2 CONTROL F6
Outputs: runs/<run>-<CELL>/out/o/ (raw readings), evaluated by evaluate.py."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

G = Path(os.environ["GWB_DIR"])
H = Path(__file__).resolve().parent  # this harness, as committed
LAUREL = G / "img" / "laurel-0.8.2-x86_64-glibc.tar.gz"
MIN_KIB = 6 * 1024 * 1024
run, cells = sys.argv[1], sys.argv[2:]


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
    r = subprocess.run(["python3", "-I", str(H / "boot.py"), f"{run}-{cell}", str(H / "guest-cell.sh"), str(d / "cell"), str(LAUREL)],
                       capture_output=True, text=True)
    print(cell, f"MemAvailable before {avail // 1024} MiB", r.stdout.strip().splitlines()[:1], flush=True)
