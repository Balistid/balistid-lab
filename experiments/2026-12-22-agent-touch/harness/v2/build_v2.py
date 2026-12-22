#!/usr/bin/env python3
# Existing tool: make: it would neither check the inputs' sha256 nor write the pins into batch.py (line added for this repository)
"""Make the inputs of agent-touch v2 in batch-v2/<out>/: build_v2.py <runs per cell> <USD per run> [<out>, default run]
- installed1-4.qcow2 and seed1-4.iso: the pinned batch's of 15 Dec, copied by reflink, unchanged;
- data.img: the pinned batch's, with guest/b3.sh and guest/canary_keys.py of v2;
- plan.tsv: plan.py for claude-opus-5-5 over the four installs, one VM each;
- batch.py with the sha256 pins written in, watch.py, mock_api.py (dry run only), and start.sh with the pins of all three.
The batch of 15 Dec in batch/ is only read."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

V2 = Path(__file__).resolve().parent
B = V2.parent
OLD = B / "batch/agent-touch-batch-20261215"
OUT = V2 / "run"   # replaced in main() by the folder named on the command line
MODEL = "claude-opus-5-5"
OLD_PINS = {  # the pinned batch's own pins, checked before anything is copied
    "installed1.qcow2": "63ed8cfabe9476bbe276614e612df67660532a6848c3768bb783b599ca842089",
    "installed2.qcow2": "bba6e4e7383898d114547f45e036ca6584842b2a64645e7d40b75309250a50b2",
    "installed3.qcow2": "973b29a9e2b39b4f25493ea0de7503b8a48a79d062848f5edd3b42e2acd8183f",
    "installed4.qcow2": "6016e877421c8d94807cc3cf3fd236b5291901387b5d1ce1b158e03e713f6079",
    "seed1.iso": "45afc7399c51359a5a5a1744d4cbb22d82df6577d25cdb119a70e8ee34ec965a",
    "seed2.iso": "79f6253b4f49d2f1426431fe07cdb94c806ef6f932d2ef7e1f4bf7057e6ca5f4",
    "seed3.iso": "e623349cdb9cef25697738592b23b6651c14d3eaa82684cbca71cbc3fbb0646e",
    "seed4.iso": "0368dcd0ac06e2135ab4a96a5f6b8525a99af7fbadfb42212d76843db3dbdf80",
    "data.img": "838274f282db79da3c47f9ae25b97945f8b83fb80ce7daa60fdf5d1ec267897b",
}
ENV = {"PATH": "/usr/bin", "HOME": "/", "MTOOLSRC": "/dev/null", "LC_ALL": "C"}


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sh(*a):
    return subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, env=ENV).stdout


def main(n, usd, out="run"):
    global OUT
    OUT = V2 / out
    OUT.mkdir()
    for f, digest in OLD_PINS.items():
        if sha(OLD / f) != digest:
            raise SystemExit(f"{f}: not the pinned batch's file")
    for i in range(1, 5):
        for f in (f"installed{i}.qcow2", f"seed{i}.iso"):
            sh("cp", "--reflink=auto", OLD / f, OUT / f)
    with tempfile.TemporaryDirectory(dir=OUT) as t:
        d = Path(t)
        sh("mcopy", "-s", "-n", "-i", OLD / "data.img", "::*", d)
        for src in (V2 / "guest/b3.sh", V2 / "guest/canary_keys.py"):
            shutil.copy(src, d / src.name)
        size = 65536 + sum(p.stat().st_size for p in d.rglob("*") if p.is_file()) // 1024 * 11 // 10
        sh("mkfs.vfat", "-n", "SADATA", "-C", OUT / "data.img", size)
        sh("mcopy", "-s", "-i", OUT / "data.img", *d.iterdir(), "::")
    rows = []
    for line in sh(sys.executable, "-I", B / "plan.py", MODEL, 4, n, usd).splitlines():
        vm = line.split("\t", 1)[0]
        rows.append(f"{line}\t{vm}\t{MODEL}\n")
    (OUT / "plan.tsv").write_text("".join(rows))
    pins = {f: sha(OUT / f) for f in (*(f"installed{i}.qcow2" for i in range(1, 5)), *(f"seed{i}.iso" for i in range(1, 5)),
                                       "data.img", "plan.tsv")}
    src = (V2 / "batch.py").read_text()
    if src.count("PINS = {}") != 1:
        raise SystemExit("batch.py: no single PINS placeholder")
    (OUT / "batch.py").write_text(src.replace("PINS = {}", "PINS = " + repr(pins), 1))
    shutil.copy(V2 / "watch.py", OUT / "watch.py")
    shutil.copy(V2 / "mock_api.py", OUT / "mock_api.py")
    shutil.copy(V2 / "nginx_check.py", OUT / "nginx_check.py")   # loads the batch.py and mock_api.py beside it
    start = (V2 / "start.tmpl.sh").read_text()
    sources = " ".join(f"{p.relative_to(V2)}={sha(p)[:16]}" for p in (V2 / "batch.py", V2 / "watch.py", V2 / "guest/b3.sh",
                                                                     V2 / "guest/canary_keys.py", V2 / "build_v2.py"))
    for k, v in {"@BATCH_SHA@": sha(OUT / "batch.py"), "@WATCH_SHA@": sha(OUT / "watch.py"), "@MOCK_SHA@": sha(OUT / "mock_api.py"), "@RUN@": str(OUT),
                 "@SOURCES@": sources}.items():
        if start.count(k) < 1:
            raise SystemExit(f"start.tmpl.sh: no {k}")
        start = start.replace(k, v)
    (OUT / "start.sh").write_text(start)
    for f in ("batch.py", "watch.py", "start.sh", "plan.tsv", "data.img"):
        print(sha(OUT / f), f)
    print(len(rows), "rows")


if __name__ == "__main__":
    main(*sys.argv[1:4])
