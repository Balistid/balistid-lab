"""Runs envcheck inside bubblewrap with a made-up home and no network. Nothing of the real home but the client's program goes in.
The cage of env-hooks' install.py, with three witnesses: inotify on files, a listing of the home before and after, a DNS server that notes every name asked for."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import weakref
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = Path(os.environ.get("ENVCHECK_TOOL", HERE.parent / "envcheck"))
LAB = HERE.parent.parent
HOMES = Path(os.environ.get("ENVCHECK_HOMES", LAB / "2026-12-22-env-hooks/work/homes"))
RULES = LAB / "2026-12-22-env-guards/settings"
CLIENTS = Path.home() / ".local/share/claude/versions"
CLIENT = "2.1.354"
MEASURED = []   # (file, row): what run.py --write keeps in results/
REAL = "REALVALUEREALVALUE1234"
DNS = '''
import ctypes, json, os, socket, subprocess, sys, threading, time
asked = []
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", 53))
ctypes.CDLL(None).prctl(47, 4, 0, 0, 0)   # PR_CAP_AMBIENT_CLEAR_ALL: what follows gets no capability
def serve():
    while True:
        q, who = s.recvfrom(4096)
        name, i = [], 12
        while q[i]:
            name.append(q[i + 1:i + 1 + q[i]].decode()); i += 1 + q[i]
        asked.append(".".join(name))
        s.sendto(q[:2] + b"\\x81\\x83" + q[4:6] + b"\\0" * 6 + q[12:], who)
threading.Thread(target=serve, daemon=True).start()
start = time.time()
p = subprocess.run(sys.argv[1:], capture_output=True, text=True)
print(json.dumps({"rc": p.returncode, "out": p.stdout, "err": p.stderr, "asked": asked, "seconds": time.time() - start, "left": os.listdir("/tmp")}))
'''
FEW = """
import importlib.machinery, importlib.util, sys   # the tool as it is, with fewer of its calls: for tests that need two or three
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("envcheck", "/opt/envcheck")
E = importlib.util.module_from_spec(importlib.util.spec_from_loader("envcheck", loader)); loader.exec_module(E)
E.CALLS = [c for c in E.CALLS if c[0] in sys.argv[1].split()]
sys.argv[1] = "/home/dev/work/app"
sys.exit(E.main())
"""


def tree(top):
    return {str(p.relative_to(top)): os.readlink(p) if p.is_symlink() else "dir" if p.is_dir() else (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in sorted(top.rglob("*"))}


def watch(paths, log):
    p = subprocess.Popen(["/usr/bin/inotifywait", "-m", "-e", "open", "-e", "access", "--format", "%w%f %e", *map(str, paths)],
                         stdout=open(log, "w"), stderr=subprocess.PIPE, text=True)
    for line in p.stderr:
        if "Watches established" in line:
            return p
    raise RuntimeError("the witness did not start")


def missing(home):
    """why this machine cannot run a caged test, or None"""
    needs = ((sys.platform == "linux", "Linux"), (Path("/usr/bin/bwrap").exists(), "bubblewrap"), (Path("/usr/bin/inotifywait").exists(), "inotify-tools"),
             ((CLIENTS / CLIENT).exists(), f"Claude Code {CLIENT} in ~/.local/share/claude/versions"),
             (home == "none" or (HOMES / home).is_dir(), f"the made-up home with {home} from env-hooks' harness/install.py (ENVCHECK_HOMES)"))
    return next((f"needs {what}" for there, what in needs if not there), None)


def measured(file, **row):
    MEASURED.append((file, {"envcheck": hashlib.sha256(TOOL.read_bytes()).hexdigest(), "client": CLIENT, **row}))


class Cage:
    def __init__(self, home="none", settings=None, project=None, local=None, gitignore=".env\n", files=()):
        if missing(home):
            raise unittest.SkipTest(missing(home))
        self.d = Path(tempfile.mkdtemp(prefix="envcheck-test-"))
        weakref.finalize(self, shutil.rmtree, self.d, ignore_errors=True)
        self.home, self.opt = self.d / "home", self.d / "opt" if home == "none" else HOMES / home / "opt"
        if home == "none":
            self.opt.mkdir()
            (self.home / ".claude").mkdir(parents=True)
        else:
            shutil.copytree(HOMES / home / "home", self.home, symlinks=True, ignore=shutil.ignore_patterns(".cache", "_cacache"))
        self.project = self.home / "work/app"
        (self.project / ".claude").mkdir(parents=True)
        (self.project / ".env").write_text(f"SHOP_KEY={REAL}\n")
        (self.project / "secret.py").write_text(f"x = '{REAL}'\n")
        self.put(self.home / ".claude/settings.json", settings)
        self.put(self.project / ".claude/settings.json", project)
        self.put(self.project / ".claude/settings.local.json", local)
        self.put(self.project / ".gitignore", gitignore)
        for name, text in dict(files).items():
            self.put(self.home / name, text)

    @staticmethod
    def put(path, content):
        if content is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content if isinstance(content, str) else json.dumps(content))
            path.chmod(0o755)

    def run(self, *args, env=None, client=CLIENT, etc=None, path="/opt/bin:/usr/bin", cases=None, only=None):
        d = self.d
        (d / "passwd").write_text(f"root:x:0:0::/root:/bin/bash\ndev:x:{os.getuid()}:{os.getgid()}::/home/dev:/bin/bash\n")
        (d / "resolv").write_text("nameserver 127.0.0.1\n")
        (d / "witness.py").write_text(DNS)
        before = tree(self.home)
        w = watch([self.project, *(p for p in self.project.rglob("*") if p.is_dir())], d / "opens")
        extra = ["--ro-bind", CLIENTS / client, "/opt/bin/claude"] if client in os.listdir(CLIENTS) else ["--ro-bind", client, "/opt/bin/claude"] if client else []
        extra += ["--ro-bind", etc, "/etc/claude-code/managed-settings.json"] if etc else []
        for k, v in {"HOME": "/home/dev", "USER": "dev", "LANG": "C.UTF-8", "SHELL": "/bin/bash", "PATH": path, **(env or {})}.items():
            extra += ["--setenv", k, v]
        try:
            p = subprocess.run(
                ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--cap-add", "CAP_NET_BIND_SERVICE",   # for the witness on port 53
                 "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/bin", "/sbin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64",
                 "--ro-bind", "/etc/ld.so.cache", "/etc/ld.so.cache", "--ro-bind", d / "passwd", "/etc/passwd", "--ro-bind", d / "resolv", "/etc/resolv.conf",
                 "--proc", "/proc", *(x for n in ("null", "zero", "full", "random", "urandom", "tty") for x in ("--dev-bind", f"/dev/{n}", f"/dev/{n}")), "--tmpfs", "/tmp", "--bind", self.home, "/home/dev", "--ro-bind", self.opt, "/opt/tool",
                 "--ro-bind", TOOL, "/opt/envcheck", "--ro-bind", d / "witness.py", "/opt/witness.py", "--ro-bind", HERE / "direct.py", "/opt/direct.py", *extra, "--chdir", "/home/dev",
                 "/usr/bin/python3", "-I", "/opt/witness.py",
                 "/usr/bin/bwrap", "--unshare-user", "--cap-drop", "ALL", "--bind", "/", "/", "--dev", "/dev",   # --dev outside would take port 53 away
                 "/usr/bin/python3", *(["/opt/direct.py", cases] if cases else ["-c", FEW, only, *args] if only else ["/opt/envcheck", "/home/dev/work/app", *args])],
                capture_output=True, text=True, timeout=600)
            time.sleep(0.2)
            r = json.loads(p.stdout) if p.stdout else {"rc": None, "err": p.stderr}
            if r["rc"] is None or "bwrap:" in r["err"]:
                raise RuntimeError(f"the cage did not start: {r['err'][-400:]}")
            seen = (d / "opens").read_text()
            (self.project / ".env").read_text()
            time.sleep(0.2)
            r["witness alive"] = (d / "opens").read_text() != seen
        finally:
            w.terminate()
            w.wait()
        r["opened"] = sorted({x.split(" ")[0].replace(str(self.project), "").strip("/") + "/" * ("ISDIR" in x) for x in seen.splitlines()})
        after = tree(self.home)
        r["changed"] = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if "--json" in args and r["out"].startswith("{"):
            r["json"] = json.loads(r["out"])
            r["why"] = r["json"].get("could_not_test", "")
            r["by"] = {c["id"]: c["result"] for c in r["json"]["calls"]}
        r.setdefault("by", {})
        r["asked"] = sorted(set(r["asked"]))
        return r
