#!/usr/bin/env python3
# Existing tool: none found (searched GitHub and the web for a command-by-command test of release-age settings, 2026-12-23)
"""Does a package manager's release-age setting hold for a command? One line, in a bubblewrap box without a network:

  python3 -I run.py npm@12.2.3 frozen project      # gate in the project file; also: none, user, command, npm-line
  python3 -I run.py --all                          # every cell three times, into ../results/cells.jsonl

It downloads the tool and Node once, checks their sums (sources.json) and keeps them in ~/.cache/balistid-lab/release-age.
Needs Linux x64, bubblewrap and Python 3.12.
"""
import base64
import concurrent.futures
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELLS = HERE.parent / "results/cells.jsonl"
SOURCES = json.loads((HERE / "sources.json").read_text())
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "balistid-lab/release-age"
COMMANDS = ("install", "add", "update", "frozen", "locked", "once", "once-cached", "global", "audit-fix", "config-get")
GATES = ("none", "project", "user", "command", "npm-line")   # npm-line: npm's setting in a project of another tool, only the install
OLD = ("npm@11.9.0", "npm@10.9.9")   # they do not know the setting: only the install
LATER = ("npm@11.2.0", "npm@11.1.0", "npm@11.0.0")   # added on 24 Dec: only the install, with the setting in the project
ASKED = ("npm@11.10.0", "npm@11.9.0", *LATER, "npm@10.9.9")   # `npm config get`, with the setting in the project
ONLY = {"global": ("npm", "pnpm"), "audit-fix": ("npm", "pnpm", "bun")}


def fetch(name):
    """the tool unpacked under CACHE, its archive checked against sources.json"""
    place = CACHE / name
    if place.exists():
        return
    source = SOURCES[name]
    print(f"downloading {source['url']}", file=sys.stderr)
    with urllib.request.urlopen(source["url"], timeout=120) as reply:
        data = reply.read()
    kind = "sha512" if "sha512" in source else "sha256"
    digest = hashlib.new(kind, data).digest()
    if source[kind] != (base64.b64encode(digest).decode() if kind == "sha512" else digest.hex()):
        raise SystemExit(f"{name}: the archive has another {kind} than sources.json")
    part = CACHE / f".{name}.part"
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    if source["url"].endswith(".zip"):
        zipfile.ZipFile(io.BytesIO(data)).extractall(part)
        (part / "bun-linux-x64/bun").chmod(0o755)
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(part, filter="data")
        for native in part.glob("package/pnpm"):
            native.chmod(0o755)
    part.rename(place)


def cell(job):
    """(the tools' output, the result) of one run in a fresh box"""
    links = [x for d in ("/bin", "/lib", "/lib64") if os.path.islink(d) for x in ("--symlink", os.readlink(d), d)]
    r = subprocess.run(["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr", *links,
                        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", "/home", "--dir", "/etc",
                        "--ro-bind", str(CACHE), "/dl", "--ro-bind", str(HERE), "/w", "/usr/bin/python3", "-I", "-B", "/w/cell.py", *job],
                       capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise SystemExit(f"{' '.join(job)}: the harness failed\n{r.stdout}{r.stderr}")
    out, _, last = r.stdout.rstrip().rpartition("\n")
    return out, json.loads(last)


def plan():
    first = [(t, c, g) for t in SOURCES if t not in ("node", "npm@11.10.0", *LATER) for c in (COMMANDS[:1] if t in OLD else COMMANDS[:-1])
             if t.split("@")[0] in ONLY.get(c, t) for g in GATES if g != "npm-line" or (c == "install" and not t.startswith("npm"))]
    return first + [(t, c, g) for c, tools in (("install", LATER), ("config-get", ASKED)) for t in tools for g in GATES[:2]]


def main(args):
    if args == ["--all"]:
        for name in SOURCES:
            fetch(name)
        jobs = plan()
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            done = list(pool.map(cell, [j for j in jobs for _ in range(3)]))
        CELLS.write_text("".join(json.dumps({"tool": t, "command": c, "gate": g, "runs": [r for _, r in done[3 * i:3 * i + 3]]}) + "\n"
                                 for i, (t, c, g) in enumerate(jobs)))
        return 0
    if len(args) != 3 or tuple(args) not in plan():
        raise SystemExit(__doc__ + "\ntools: " + " ".join(t for t in SOURCES if t != "node") + "\ncommands: " + " ".join(COMMANDS) + "\ngates: " + " ".join(GATES))
    fetch("node")
    fetch(args[0])
    out, result = cell(args)
    print(out)
    if "answer" in result:
        print(f"\n{args[0]}, gate: {args[2]}. It answers {result['answer']}, exit {result['exit']}.")
        return 0
    print(f"\n{args[0]}, {args[1]}, gate: {args[2]}. Got {result['version']} (1.0.0 is 30 days old, 1.1.0 is 3 days old, the gate asks for 7), exit {result['exit']}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
