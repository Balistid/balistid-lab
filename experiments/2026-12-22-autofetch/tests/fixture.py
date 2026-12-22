# invented runs in the format guest-fetch.sh writes, and helpers to run the old scripts beside the new ones
import json, subprocess, sys, tempfile
from pathlib import Path

B = Path(__file__).resolve().parent.parent / "harness"
SCORE = B / "score"
sys.path.insert(0, str(SCORE))
T = 1797900000
OLD, NEW, LIB = "a" * 64, "b" * 64, "c" * 64
PH = {"manifest pre": -3, "version-start": -3, "session-start": 0, "session-end": 180, "idle-start": 240, "idle-end": 780,
      "manifest idle": 780, "restart-start": 781, "rerun-start": 783, "rerun-end": 903, "manifest end": 934, "done": 934}
NPM = "/home/dev/.npm-global/lib/node_modules"


def tmp():
    return tempfile.TemporaryDirectory()


def E(t, pid, kind, path, exe="/usr/local/bin/node", argv0="node", argv=""):
    e = {"t": T + t, "pid": pid, "uid": 1000, "exe": exe, "argv0": argv0, "path": path, "kind": kind}
    if kind == "exec": e["argv"] = argv
    return e


def mkrun(root, name, cell="gemini previous 600 0.74.0", pre=(), idle=None, end=(), ev=(), maps=(), net=(), proc=(),
          ph=None, restart_ver="0.74.0", rerun=12, fail=None, invalid=None, extra=None, manifests=True, post=None):
    d = Path(root) / name; o = d / "out" / "o"; o.mkdir(parents=True, exist_ok=True)
    (d / "provenance.txt").write_text("accel kvm\n"); (d / "input-hashes.txt").write_text("")
    ph = ph or PH
    (o / "phases.txt").write_text("".join(f"{k} {T + v}{' 9' if k.startswith('manifest') else ''}\n" for k, v in ph.items()))
    (o / "cell.txt").write_text(cell + "\n")
    v0 = cell.split()[3]
    (o / "version.txt").write_text(f"== pre 1\n{v0}\n/x\n== restart 2\n{restart_ver}\n/x\n")
    (o / "control.txt").write_text("1\nread 1 exec 1 maps 1\n")
    (o / "session-samples.txt").write_text("18\n"); (o / "rerun-samples.txt").write_text(f"{rerun}\n")
    idle = end if idle is None else idle
    if manifests:
        for n, rows in (("pre", pre), ("idle", idle), ("end", end)):
            (o / f"manifest-{n}.tsv").write_text("".join(f"{s}\t{z}\t0o755\t{k}\t{p}\n" for s, z, k, p in rows))
    (o / "open.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ev))
    (o / "maps.jsonl").write_text("".join(json.dumps({"t": T + t, "pid": 9, "exe": p, "argv": "x", "path": p, "deleted": dl}) + "\n" for t, p, dl in maps))
    (o / "proc.jsonl").write_text("".join(json.dumps(s) + "\n" for s in proc))
    if net: (d / "net.jsonl").write_text("".join(json.dumps({"t": T + t, **r}) + "\n" for t, r in net))
    if fail: (o / "FAIL.txt").write_text(fail + "\n")
    if invalid: (d / "INVALID.txt").write_text(invalid + "\n")
    for k, v in (extra or {}).items(): (o / k).write_text(v)
    for k, v in (post or {}).items():
        (o / "post").mkdir(exist_ok=True); (o / "post" / k).write_text(v)
    return d


def old(script, *args):
    r = subprocess.run([sys.executable, "-I", str(B / script), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def new(run, base=None):
    import evaluate
    return evaluate.evaluate(run, base)


def new_cli(*args):
    r = subprocess.run([sys.executable, "-I", str(SCORE / "evaluate.py"), *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr
