# Existing tool: GNU parallel --memfree (https://www.gnu.org/software/parallel/): it waits for memory and can kill a running job to free it; a cell must never be killed midway, so this loop stops instead.
"""Run release-watch cells one at a time, each in its own boot of row 17's boot.py, with no network device and the
overlay grown by 4 GiB (predictions/codex-0157.md, Setup). Every input is checked against the sha256 the prediction
lists before any boot; Node's sha256 is added to NODE_SHA by a commit before the first counted run, and until then
only a run whose name starts with "dry" may start. iron-sensor (W2, W2') goes on the disk pinned; a counted run needs
it, a dry run may go without. GWB_LOCK names the heavy-run lock file, or "none" where the host runs nothing else.

  python3 -I cells_rw.py <run name> CELL [CELL ...]      CELL: V156 or V157
Inputs in RW_INPUTS (default $GWB_DIR/img): the four Codex tarballs, node-v22.*-linux-x64.tar.xz, and optionally
iron-sensor_0.1.1_linux_amd64.tar.gz. Outputs: runs/<run>-<CELL>/out/o/, scored by evaluate_rw.py."""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

G = Path(os.environ["GWB_DIR"])
H = Path(__file__).resolve().parent
BOOT = H.parents[1] / "2026-12-12-green-while-blind" / "harness" / "boot.py"
INPUTS = Path(os.environ.get("RW_INPUTS", G / "img"))
PINNED = {  # predictions/codex-0157.md, Setup
    "codex-0.156.0.tgz": "5ce491a5ba3c0c2489594dfb6807c7c0b51166882e080772659f06f0c1fdc5d6",
    "codex-0.156.0-linux-x64.tgz": "e16d3ee5f51562cdb83a523ac5f2b8929fe4693c744e1484d478112f52e3a239",
    "codex-0.157.0.tgz": "f15a756cb568359327c47afcb5a6c5a5ce03215a96bbb284eef9e0ebd991f214",
    "codex-0.157.0-linux-x64.tgz": "8cc62b1a3b0d7fd2c3227c2b82a8c442bedff52a7b30b69850686e6f5129abd3",
    "iron-sensor_0.1.1_linux_amd64.tar.gz": "59b52c29f2a0e42caf6815ac35e7a84f8886be1a7c1656eb9de561cb115ac48c",
}
NODE_SHA = "d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2"   # node-v22.24.0, predictions/codex-0157.md
VERSION = {"V156": "0.156.0", "V157": "0.157.0"}
MIN_KIB = 6 * 1024 * 1024


def sha(p):
    with open(p, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def inputs_for(cell, run):
    """the files that go on the cell's data disk, each checked; exits on any mismatch"""
    v = VERSION[cell]
    files = [INPUTS / f"codex-{v}.tgz", INPUTS / f"codex-{v}-linux-x64.tgz"]
    for f in files:
        if sha(f) != PINNED[f.name]:
            sys.exit(f"{f.name}: sha256 is not the pinned one")
    nodes = sorted(INPUTS.glob("node-v22.*-linux-x64.tar.xz"))
    if len(nodes) != 1:
        sys.exit(f"want exactly one node-v22.*-linux-x64.tar.xz in {INPUTS}, found {len(nodes)}")
    if NODE_SHA and sha(nodes[0]) != NODE_SHA:
        sys.exit(f"{nodes[0].name}: sha256 is not the pinned one")
    if not NODE_SHA and not run.startswith("dry"):
        sys.exit("Node's sha256 is not pinned yet: only a run named dry* may start")
    files.append(nodes[0])
    iron = INPUTS / "iron-sensor_0.1.1_linux_amd64.tar.gz"
    if iron.exists():
        if sha(iron) != PINNED[iron.name]:
            sys.exit(f"{iron.name}: sha256 is not the pinned one")
        files.append(iron)
    elif not run.startswith("dry"):
        sys.exit("a counted run needs iron-sensor (W2, W2')")
    return files


def available_kib():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1])
    return 0


def main(argv):
    run, cells = argv[1], argv[2:]
    if not cells or set(cells) - set(VERSION):
        sys.exit(f"cells must be among {' '.join(VERSION)}, got {cells}")
    lock = os.environ.get("GWB_LOCK")
    if not lock:
        sys.exit("set GWB_LOCK to the heavy-run lock file, or to none on a host that runs nothing else")
    env = dict(os.environ, GWB_NONET="1", GWB_GROW="4")
    if lock == "none":
        env.pop("GWB_LOCK")
    for cell in cells:
        files = inputs_for(cell, run)
        avail = available_kib()
        if avail < MIN_KIB:
            print(f"STOP before {cell}: MemAvailable {avail // 1024} MiB < 6 GiB", flush=True)
            return 3
        d = Path(tempfile.mkdtemp(prefix=f"rw-{cell}-", dir=os.environ.get("TMPDIR", "/tmp")))
        try:
            (d / "cell").write_text(cell + "\n")
            (d / "blue-persist.rules").write_text(
                subprocess.run(["python3", "-I", str(H / "blue_rules.py"), "/home/dev"], capture_output=True, text=True,
                               check=True).stdout)
            r = subprocess.run(["python3", "-I", str(BOOT), f"{run}-{cell}", str(H / "guest-rw-cell.sh"), str(d / "cell"),
                                str(d / "blue-persist.rules"), *map(str, files)], capture_output=True, text=True, env=env)
        finally:
            for f in d.iterdir():
                f.unlink()
            d.rmdir()
        print(cell, f"MemAvailable before {avail // 1024} MiB", r.stdout.strip().splitlines()[:1], f"boot rc {r.returncode}",
              flush=True)
        if r.returncode != 0:   # boot.py prints the serial log's tail to stdout
            print(r.stdout.strip()[-3000:], r.stderr.strip()[-2000:], sep="\n", flush=True)
            return 200 if r.returncode == 200 else 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
