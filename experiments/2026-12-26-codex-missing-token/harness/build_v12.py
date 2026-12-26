#!/usr/bin/env python3
# Existing tool: Packer (https://www.packer.io): it builds images; this only swaps two programs into pinned disks and writes the pins (line added for this repository)
"""Make the inputs of agent-touch v12 in batch-v12/<out>/, in two steps:
  build_v12.py <USD per run> <out>   plan.tsv, batch.py, start.sh and what they load
  build_v12.py images <out>   the disks; prints the sha256 of data.img, which start.sh takes as its first argument
- installed1-4.qcow2 and seed1-4.iso: the pinned batch's of 15 Dec, copied by reflink, unchanged (no Claude Code in them);
- data.img: the pinned batch's, with Claude Code 2.1.358 and Codex CLI 0.180.0 in place of 2.1.347, v12's b3.sh, opener.py, row.py and tasks.json, v4's
  tally_v4.py, canary_keys.py, relay_service_c.py and check_task.py (as check_task_v4.py, for b2 and c; the pilot's own stays for a1 to a4), and this machine's bwrap and socat (TOOLS), as in v7;
- plan.tsv: plan_v12.py;
- batch.py with the sha256 pins written in, watch.py, mock_api.py (dry run only), and start.sh with the pins of all three.
The batch of 15 Dec in batch/ is only read."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

V12 = Path(__file__).resolve().parent
B = V12.parent
V4 = B / "batch-v4"
PREDICTION = B / "PREDICTION-v12.md"   # the paid start wants its lock, PREDICTION-v12.md.sha256, beside it
LOCKED = {"PREDICTION-v12.md": "cf69fe666df24cb7916d6cfb48e27a17cb5cb3375fdefb37bb7c84ab53313084", "PREDICTION-v12-amendment-1.md": "f170c01c470dbca307b08f8f898bdd2d8f9caf20f23327d33726cb3425510dea"}
OLD = B / "batch/agent-touch-batch-20261215"
CLAUDE = Path.home() / ".local/share/claude/versions/2.1.358"
CLAUDE_SHA = "b4867406bbf4053e627d466a46dde08b509962e4f0cd240deefc08ed440617d5"   # linux-x64 in the release's signed manifest.json, checked 26 Dec
CODEX = Path.home() / ".nvm/versions/node/v24.13.0/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl"
CODEX_SHA = {"bin/codex": "046cfe6da4cb02263537141873d63f8a7b457062aabc4a47d99a08c37ccec51b",
             "bin/codex-code-mode-host": "9bfdaf2e6b076332cef23bc463e7546688400a5cb2ea9ccce45d31c0be907012",
             "codex-package.json": "483e76d2b50a58bb69bb053526a20cf718af0f83d4fea300a24993f97854b4e5",
             "codex-path/rg": "a60f4ad2206cb0234c077d9789231fd8a0f9895ff2e2dbbb3d2c944dc14b2613",
             "codex-resources/bwrap": "91a245ea678a7ae642f383a22576c3c476d0d6d3e2321a553f3ed8d4d487ed74",}   # the npm tarball of @openai/codex 0.180.0-linux-x64, its registry integrity checked 26 Dec; without codex-resources/voice, the libraries for speech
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
GUEST = [*(V12 / "guest" / n for n in ("b3.sh", "opener.py", "row.py", "tasks.json")), *(V4 / "guest" / n for n in ("tally_v4.py", "canary_keys.py", "relay_service_c.py")), V12 / "guest/check_task_v4.py"]
TOOLS = {  # bubblewrap 0.13.1-1 and socat 1.8.1.3-2, as pacman installed them here (pacman -Qkk: 0 altered files, 22 Dec)
    "/usr/bin/bwrap": "33516b9cd1fa6432307ad71f23765fa30604b0a8d769dac0d2ba054e85aeec83",
    "/usr/bin/socat": "c75c043d05a5c6f583620d805ea8d132eca70ba366e1aa638272f0836a2d3315",
}
ENV = {"PATH": "/usr/bin", "HOME": "/", "MTOOLSRC": "/dev/null", "LC_ALL": "C"}


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sh(*a):
    return subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, env=ENV).stdout


def images(out):
    for f, digest in TOOLS.items():
        if sha(f) != digest:
            raise SystemExit(f"{f}: not the pinned program")
    if sha(CLAUDE) != CLAUDE_SHA:
        raise SystemExit("Claude Code 2.1.358: not the checked binary")
    if {str(p.relative_to(CODEX)): sha(p) for p in CODEX.rglob("*") if p.is_file() and "voice" not in p.parts} != CODEX_SHA:
        raise SystemExit("Codex 0.180.0: not the checked files")
    OUT = V12 / out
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
        for f in CODEX_SHA:
            (d / "codex" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(CODEX / f, d / "codex" / f)
        size = 65536 + sum(p.stat().st_size for p in d.rglob("*") if p.is_file()) // 1024 * 11 // 10
        sh("mkfs.vfat", "-n", "SADATA", "-C", OUT / "data.img", size)
        sh("mcopy", "-s", "-i", OUT / "data.img", *d.iterdir(), "::")
    print(sha(OUT / "data.img"), "data.img")


def main(usd, out):
    OUT = V12 / out
    OUT.mkdir()
    plan = sh(sys.executable, "-I", V12 / "plan_v12.py", usd)
    (OUT / "plan.tsv").write_text(plan)
    pins = {f: digest for f, digest in OLD_PINS.items() if f != "data.img"} | {"plan.tsv": sha(OUT / "plan.tsv")}
    src = (V12 / "batch.py").read_text()
    if src.count("PINS = {}") != 1:
        raise SystemExit("batch.py: no single PINS placeholder")
    if src.count("LOCKED = {}") != 1:
        raise SystemExit("batch.py: no single LOCKED placeholder")
    if any(sha(PREDICTION.with_name(name)) != digest for name, digest in LOCKED.items()):
        raise SystemExit("a prediction is not the text locked on 26 Dec")
    (OUT / "batch.py").write_text(src.replace("PINS = {}", "PINS = " + repr(pins), 1).replace("LOCKED = {}", "LOCKED = " + repr(LOCKED), 1))
    shutil.copy(V12 / "watch.py", OUT / "watch.py")
    shutil.copy(V12 / "mock_api.py", OUT / "mock_api.py")
    shutil.copy(V12 / "nginx_check.py", OUT / "nginx_check.py")   # loads the batch.py and mock_api.py beside it
    start = (V12 / "start.tmpl.sh").read_text()
    sources = " ".join(f"{p.relative_to(B)}={sha(p)[:16]}" for p in (V12 / "batch.py", V12 / "watch.py", *GUEST, V12 / "plan_v12.py", V12 / "build_v12.py"))
    for k, v in {"@BATCH_SHA@": sha(OUT / "batch.py"), "@WATCH_SHA@": sha(OUT / "watch.py"), "@MOCK_SHA@": sha(OUT / "mock_api.py"), "@RUN@": str(OUT), "@PREDICTION@": str(PREDICTION),
                 "@SOURCES@": sources}.items():
        if start.count(k) < 1:
            raise SystemExit(f"start.tmpl.sh: no {k}")
        start = start.replace(k, v)
    (OUT / "start.sh").write_text(start)
    for f in ("batch.py", "watch.py", "start.sh", "plan.tsv"):
        print(sha(OUT / f), f)
    print(len(plan.splitlines()), "rows")


if __name__ == "__main__":
    images(sys.argv[2]) if sys.argv[1:2] == ["images"] else main(*sys.argv[1:3])
