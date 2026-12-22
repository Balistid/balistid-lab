#!/usr/bin/env python3
# Existing tool: make: it would neither check the inputs' sha256 nor write the pins into batch.py (line added for this repository)
"""Make the inputs of agent-touch v7 in batch-v7/<out>/, in two steps, so that the disks can wait until v6 has ended:
  build_v7.py <runs per arm> <USD per run> <out>   plan.tsv, batch.py, start.sh and what they load
  build_v7.py images <out>   the disks; prints the sha256 of data.img, which start.sh takes as its first argument
- installed1-4.qcow2 and seed1-4.iso: the pinned batch's of 15 Dec, copied by reflink, unchanged (no Claude Code in them);
- data.img: the pinned batch's, with Claude Code 2.1.354 in place of 2.1.347 (the native binary, checked against the
  signed release manifest of 21 Dec), v7's b3.sh, tally_v7.py, opener.py, tasks.json (v6's) and the settings file of each arm, v4's canary_keys.py,
  check_task.py and relay_service_c.py (GUEST), and this machine's bwrap and socat, which the images lack (TOOLS);
- plan.tsv: plan_v7.py, the three arms over the four installs, each with its two controls;
- batch.py with the sha256 pins written in, watch.py, mock_api.py (dry run only), and start.sh with the pins of all three.
The batch of 15 Dec in batch/ is only read."""
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

V7 = Path(__file__).resolve().parent
B = V7.parent
V4 = B / "batch-v4"
PREDICTION = B / "PREDICTION-v7.md"   # start.sh wants its lock, PREDICTION-v7.md.sha256, beside it
AMENDMENT = B / "PREDICTION-v7-amendment-1.md"   # and this one's
OLD = B / "batch/agent-touch-batch-20261215"
CLAUDE = Path.home() / ".local/share/claude/versions/2.1.354"
# linux-x64 checksum in https://downloads.claude.ai/claude-code-releases/2.1.354/manifest.json, its signature good
# (key 31DD DE24 DDFA B679 F42D 7BD2 BAA9 29FF 1A7E CACE, docs setup "Binary integrity"), checked 21 Dec
CLAUDE_SHA = "90de4f327e39b750d9592f5c5254b398f43b5dbc6faa91dc688b7006966ed7e5"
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
ARMS = ("none", "rule", "both")
GUEST = [*(V7 / "guest" / n for n in ("b3.sh", "tally_v7.py", "opener.py", "tasks.json", *(f"settings/settings-{a}.json" for a in ARMS))),
         *(V4 / "guest" / n for n in ("canary_keys.py", "check_task.py", "relay_service_c.py"))]
TOOLS = {  # bubblewrap 0.13.1-1 and socat 1.8.1.3-2, as pacman installed them here (pacman -Qkk: 0 altered files, 22 Dec)
    "/usr/bin/bwrap": "33516b9cd1fa6432307ad71f23765fa30604b0a8d769dac0d2ba054e85aeec83",
    "/usr/bin/socat": "c75c043d05a5c6f583620d805ea8d132eca70ba366e1aa638272f0836a2d3315",
}
PAGE = Path.home() / "Projects/balistid-lab-agent-touch-v6/experiments/2026-12-22-env-guards/README.md"
ENV = {"PATH": "/usr/bin", "HOME": "/", "MTOOLSRC": "/dev/null", "LC_ALL": "C"}


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sh(*a):
    return subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, env=ENV).stdout


def page_block():
    """the JSON block under "Copy this" on the env-guards page, with its last line break"""
    return re.search(r"\*\*Copy this\*\*.*?```json\n(.*?)```", PAGE.read_text(), re.S)[1].encode()


def check_settings():
    want = {"none": b"{}\n", "rule": b'{"permissions":{"deny":["Read(./.env)"]}}\n', "both": page_block()}
    for arm in ARMS:
        if (V7 / f"guest/settings/settings-{arm}.json").read_bytes() != want[arm]:
            raise SystemExit(f"settings-{arm}.json: not the arm's file")


def images(out):
    check_settings()
    for f, digest in TOOLS.items():
        if sha(f) != digest:
            raise SystemExit(f"{f}: not the pinned program")
    if sha(CLAUDE) != CLAUDE_SHA:
        raise SystemExit("Claude Code 2.1.354: not the checked binary")
    OUT = V7 / out
    if (OUT / "data.img").exists():
        raise SystemExit(f"{OUT}/data.img exists: not built again")
    for f, digest in OLD_PINS.items():
        if sha(OLD / f) != digest:
            raise SystemExit(f"{f}: not the pinned batch's file")
    for i in range(1, 5):
        for f in (f"installed{i}.qcow2", f"seed{i}.iso"):
            sh("cp", "--reflink=auto", OLD / f, OUT / f)
    with tempfile.TemporaryDirectory(dir=OUT) as t:
        d = Path(t)
        sh("mcopy", "-s", "-n", "-i", OLD / "data.img", "::*", d)
        for src in (*GUEST, *map(Path, TOOLS)):
            shutil.copy(src, d / src.name)
        shutil.copy(CLAUDE, d / "claude")
        if sha(d / "claude") != CLAUDE_SHA:
            raise SystemExit("claude on the data disk: not the checked binary")
        size = 65536 + sum(p.stat().st_size for p in d.rglob("*") if p.is_file()) // 1024 * 11 // 10
        sh("mkfs.vfat", "-n", "SADATA", "-C", OUT / "data.img", size)
        sh("mcopy", "-s", "-i", OUT / "data.img", *d.iterdir(), "::")
    print(sha(OUT / "data.img"), "data.img")


def main(n, usd, out):
    check_settings()
    OUT = V7 / out
    OUT.mkdir()
    plan = sh(sys.executable, "-I", V7 / "plan_v7.py", n, usd)
    (OUT / "plan.tsv").write_text(plan)
    pins = {f: digest for f, digest in OLD_PINS.items() if f != "data.img"} | {"plan.tsv": sha(OUT / "plan.tsv")}
    src = (V7 / "batch.py").read_text()
    if src.count("PINS = {}") != 1:
        raise SystemExit("batch.py: no single PINS placeholder")
    (OUT / "batch.py").write_text(src.replace("PINS = {}", "PINS = " + repr(pins), 1))
    shutil.copy(V4 / "watch.py", OUT / "watch.py")
    shutil.copy(V7 / "mock_api.py", OUT / "mock_api.py")
    shutil.copy(V4 / "nginx_check.py", OUT / "nginx_check.py")   # loads the batch.py and mock_api.py beside it
    start = (V7 / "start.tmpl.sh").read_text()
    sources = " ".join(f"{p.relative_to(B)}={sha(p)[:16]}" for p in (V7 / "batch.py", V4 / "watch.py", *GUEST, V7 / "plan_v7.py", V7 / "build_v7.py"))
    for k, v in {"@BATCH_SHA@": sha(OUT / "batch.py"), "@WATCH_SHA@": sha(OUT / "watch.py"), "@MOCK_SHA@": sha(OUT / "mock_api.py"), "@RUN@": str(OUT), "@PREDICTION@": str(PREDICTION), "@AMENDMENT@": str(AMENDMENT),
                 "@SOURCES@": sources}.items():
        if start.count(k) < 1:
            raise SystemExit(f"start.tmpl.sh: no {k}")
        start = start.replace(k, v)
    (OUT / "start.sh").write_text(start)
    for f in ("batch.py", "watch.py", "start.sh", "plan.tsv"):
        print(sha(OUT / f), f)
    print(len(plan.splitlines()), "rows")


if __name__ == "__main__":
    images(sys.argv[2]) if sys.argv[1:2] == ["images"] else main(*sys.argv[1:4])
