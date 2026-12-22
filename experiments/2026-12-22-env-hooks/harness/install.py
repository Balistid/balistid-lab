# Existing tool: each tool's own installer: it needs the network and writes into the real home; this runs the same commands in a cage from pinned files
"""Installs each tool of tools.json as its README says, inside bubblewrap without network, into a made-up home of its own: install.py <downloads> [tool ...]
<downloads> holds the files that tools.json lists; every sum is checked first. The homes land in work/homes/, the settings files in settings/."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EXP.parent / "2026-12-22-env-guards/harness"))
import run as R   # noqa: E402

TOOLS = json.loads((EXP / "harness/tools.json").read_text())
HOMES = EXP / "work/homes"


def cage(home, *args):
    """the bubblewrap line of env-guards' run.py, with a home that stays"""
    d = home.parent
    (d / "passwd").write_text(f"root:x:0:0::/root:/bin/bash\ndev:x:{os.getuid()}:{os.getgid()}::/home/dev:/bin/bash\n")
    (d / "group").write_text(f"root:x:0:\ndev:x:{os.getgid()}:\n")
    return ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--cap-drop", "ALL",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/bin", "/sbin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64",
            "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache", "--ro-bind", d / "passwd", "/etc/passwd", "--ro-bind", d / "group", "/etc/group",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--bind", home, "/home/dev", "--ro-bind", R.CLAUDE, "/opt/claude", *args]


def unpack(tool, downloads, to):
    """the tool's pinned files: archives unpacked under the names of tools.json, others as they are"""
    for f in tool["files"]:
        path = downloads / f["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != f["sha256"]:
            raise SystemExit(f"{path}: not the pinned sum")
        if "unpack" not in f:
            (to / "files").mkdir(exist_ok=True)
            shutil.copy(path, to / "files")
            continue
        with tarfile.open(path) as t, tempfile.TemporaryDirectory(dir=to) as tmp:
            t.extractall(tmp, filter="data")
            next(Path(tmp).iterdir()).rename(to / f["unpack"])
    if "local source" in tool:
        path = to / tool["local source"]["catalogue"]
        c = json.loads(path.read_text())
        for p in c["plugins"]:
            if p["name"] == tool["local source"]["plugin"]:
                p["source"] = tool["local source"]["path"]
        path.write_text(json.dumps(c, indent=2) + "\n")


def install(name, downloads):
    d = Path(tempfile.mkdtemp(prefix=f"{name}.", dir=EXP / "work"))
    home, files = d / "home", d / "opt"
    files.mkdir()
    (home / ".claude").mkdir(parents=True)
    for f in (".gitconfig", ".bashrc"):
        shutil.copy(EXP / "work/b2" / f, home)
    tool = TOOLS.get(name, {"files": [], "install": []})
    unpack(tool, downloads, files)
    log = []
    for command in tool["install"]:
        p = subprocess.run([*cage(home), "--ro-bind", files, "/opt/tool", "--symlink", "/opt/claude", "/opt/bin/claude", "--chdir", "/home/dev",
                            "--setenv", "HOME", "/home/dev", "--setenv", "PATH", "/home/dev/.local/bin:/opt/bin:/usr/bin", "--setenv", "LANG", "C.UTF-8",
                            "/bin/bash", "-c", command], capture_output=True, text=True, timeout=300, env=R.CLEAN, stdin=subprocess.DEVNULL)
        log.append(f"$ {command}\n{p.stdout}{p.stderr}[exit {p.returncode}]\n")
        print(log[-1], flush=True)
        if p.returncode:
            raise SystemExit(f"{name}: the install failed")
    (d / "install.log").write_text("".join(log))
    HOMES.mkdir(exist_ok=True)
    d.rename(HOMES / name)
    if (HOMES / name / "home/.claude/settings.json").exists():
        shutil.copy(HOMES / name / "home/.claude/settings.json", EXP / "settings" / f"{name}.json")


if __name__ == "__main__":
    os.umask(0o077)
    R.B = EXP
    (EXP / "work").mkdir(mode=0o700, exist_ok=True)
    R.base()
    for n in sys.argv[2:] or ["none", *TOOLS]:
        install(n, Path(sys.argv[1]).resolve())
