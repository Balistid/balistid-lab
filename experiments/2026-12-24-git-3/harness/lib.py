# Existing tool: stackness.dev, "Git SHA-256 repository compatibility" (https://stackness.dev/blog): tests git libraries, not everyday tools.
"""Shared parts of the harness: test repositories, a local HTTP server, step logging, screen capture."""
import http.server
import json
import os
import pty
import re
import select
import shutil
import signal
import struct
import subprocess
import termios
import threading
import time
import fcntl

R = os.environ["R"]
BIN = f"{R}/bin"
NODE = f"{BIN}/node/bin/node"
NM = f"{R}/npmtools/node_modules"
PY = f"{R}/pyenv/main/bin/python"
PORT = 8080
URL = f"http://127.0.0.1:{PORT}/dep.git"

# arm: (hash of the test repository, how it is created, which git the user has, extra git config)
ARMS = {
    "sha1": ("sha1", "2.98", "2.98", {}),
    "sha256": ("sha256", "2.98", "2.98", {}),
    "def256": ("sha1", "2.98", "2.98", {"init.defaultObjectFormat": "sha256"}),
    "git3": ("sha1", "2.98", "3pre", {}),
    "git3pin": ("sha1", "2.98", "3pre", {"init.defaultObjectFormat": "sha1"}),
    "git3new": ("sha256", "2.98", "3pre", {}),
    "git3bare": ("sha1", "2.98", "3pre", {"safe.bareRepository": "all"}),
    "nowexpl": ("sha1", "2.98", "2.98", {"safe.bareRepository": "explicit"}),
    "git3expl": ("sha1", "2.98", "3pre", {"safe.bareRepository": "explicit"}),
    "g3bare": ("sha256", "3pre", "3pre", {"safe.bareRepository": "all"}),
    "g3repo": ("sha256", "3pre", "3pre", {}),
}
FETCH = ["sha1", "sha256", "def256", "git3", "git3pin", "git3new"]
LOCAL = ["sha1", "sha256", "g3repo"]
GITDIR = {"2.98": "/usr/bin", "3pre": f"{BIN}/git-3preview/bin", "2.34": f"{BIN}/git-2.34.1/bin", "2.43": f"{BIN}/git-2.43.0/bin"}

CLEAR = re.compile(r"sha-?256|hash algorithm|object[ _-]?format|mismatched algorithms|40[- ](?:hex )?character", re.I)
CRASHED = re.compile(r"Traceback \(most recent call last\)|panicked at|Segmentation fault|SIGSEGV|core dumped|AssertionError|runtime error:|Uncaught|TypeError:|AttributeError", re.I)
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][A-Z0-9]|\r")


class Fail(Exception):
    def __init__(self, outcome, quote):
        self.outcome, self.quote = outcome, quote


class NoLock(Exception):
    pass


FILES = {
    "package.json": '{"name":"dep","version":"1.0.0","main":"index.js"}\n',
    "index.js": 'module.exports = require("fs").readFileSync(__dirname + "/MARK", "utf8").trim()\n',
    "Cargo.toml": '[package]\nname = "dep"\nversion = "1.0.0"\nedition = "2021"\ndescription = "d"\nlicense = "MIT"\n',
    "src/lib.rs": 'pub const MARK: &str = include_str!("../MARK");\n',
    "go.mod": "module example.test/dep.git\n\ngo 1.24\n",
    "dep.go": 'package dep\n\nimport _ "embed"\n\n//go:embed MARK\nvar Mark string\n',
    "composer.json": '{"name":"acme/dep","description":"d","license":"MIT"}\n',
    ".pre-commit-hooks.yaml": "- id: mark\n  name: mark\n  entry: mark.sh\n  language: script\n  verbose: true\n",
    "mark.sh": '#!/bin/sh\ncat "$(dirname "$0")/MARK"\n',
    "pyproject.toml": '[project]\nname = "dep"\nversion = "1.0.0"\nrequires-python = ">=3.9"\ndependencies = []\n\n[build-system]\nrequires = []\nbuild-backend = "backend"\nbackend-path = ["_b"]\n',
    "_b/backend.py": '''import zipfile, os
D = "dep-1.0.0.dist-info"
META = "Metadata-Version: 2.1\\nName: dep\\nVersion: 1.0.0\\nRequires-Python: >=3.9\\n"
WHEEL = "Wheel-Version: 1.0\\nGenerator: t\\nRoot-Is-Purelib: true\\nTag: py3-none-any\\n"
def prepare_metadata_for_build_wheel(d, config_settings=None):
    os.makedirs(os.path.join(d, D)); open(os.path.join(d, D, "METADATA"), "w").write(META); open(os.path.join(d, D, "WHEEL"), "w").write(WHEEL)
    return D
def build_wheel(d, config_settings=None, metadata_directory=None):
    n = "dep-1.0.0-py3-none-any.whl"; mark = open("MARK").read().strip()
    files = {"dep.py": f"MARK = {mark!r}\\n", f"{D}/METADATA": META, f"{D}/WHEEL": WHEEL}
    rec = "".join(f"{k},,\\n" for k in files) + f"{D}/RECORD,,\\n"
    with zipfile.ZipFile(os.path.join(d, n), "w") as z:
        for k, v in files.items(): z.writestr(k, v)
        z.writestr(f"{D}/RECORD", rec)
    return n
def build_sdist(d, config_settings=None): raise NotImplementedError
''',
}


class Run:
    """One run of one row in one arm. Everything lives in a fresh directory on the box's tmpfs."""

    def __init__(self, row, arm, n):
        self.row, self.arm, self.n = row, arm, n
        self.fmt, self.maker, self.user_git, self.cfg = ARMS[arm]
        self.hexlen = 64 if self.fmt == "sha256" else 40
        self.w = f"/tmp/r/{row}-{arm}-{n}"
        os.makedirs(self.w)
        self.steps, self.checks, self.srv = [], {}, None
        self.extra = {}  # more files for the test repository
        self.home("home")

    # -- environment
    def home(self, name):
        """A fresh home directory: no caches from an earlier install."""
        h = f"{self.w}/{name}"
        os.makedirs(h)
        cfg = {"user.name": "tester", "user.email": "t@example.test", "init.defaultBranch": "main", "protocol.file.allow": "always", "advice.detachedHead": "false", **self.cfg}
        with open(f"{h}/.gitconfig", "w") as f:
            for k, v in cfg.items():
                sec, key = k.rsplit(".", 1)
                f.write(f"[{sec}]\n\t{key} = {v}\n")
            f.write(f'[url "{URL}"]\n\tinsteadOf = https://example.test/dep.git\n\tinsteadOf = http://example.test/dep.git\n\tinsteadOf = https://example.test/dep\n')
        self.h = h

    def env(self, git=None, **extra):
        p = [f"{BIN}/node/bin", BIN, "/usr/bin"]
        g = git or self.user_git
        if g != "2.98":
            p.insert(0, GITDIR[g])
        e = {"HOME": self.h, "PATH": ":".join(p), "LANG": "C.UTF-8", "TERM": "xterm-256color", "R": R, "TZ": "UTC", "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_PAGER": "cat", "PAGER": "cat", "USER": "u"}
        e.update(extra)
        return e

    # -- steps
    def step(self, cmd, cwd=None, git=None, timeout=60, must=True, inp=None, **extra):
        cwd = cwd or self.w
        t0 = time.time()
        p = subprocess.Popen(cmd, cwd=cwd, env=self.env(git, **extra), stdin=subprocess.PIPE if inp is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            out, _ = p.communicate(inp.encode() if inp is not None else None, timeout=timeout)
            code = p.returncode
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
            code = "timeout"
        txt = ANSI.sub("", out.decode("utf8", "replace"))
        self.steps.append({"cmd": self.short(" ".join(cmd)), "exit": code, "s": round(time.time() - t0, 2), "out": self.short(txt[-2500:])})
        if must and code != 0:
            raise Fail(classify(self.short(txt), code), self.short(quote(txt)))
        return code, txt

    def short(self, s):
        return s.replace(self.w, "$W").replace(R, "$R")

    def check(self, name, ok, detail=""):
        self.checks[name] = {"ok": bool(ok), "detail": self.short(str(detail))[:400]}
        return ok

    # -- git repositories (only ever inside the box; the top level is checked before every write)
    def g(self, repo, *a, git="2.98", must=True, **extra):
        return self.step(["git", "-C", repo, *a], git=git, must=must, **extra)[1].strip()

    def init(self, path, fmt=None, maker=None):
        maker = maker or self.maker
        os.makedirs(path)
        a = [] if (maker == "3pre" and fmt is None) else [f"--object-format={fmt or self.fmt}"]
        self.step(["git", "init", "-q", *a, path], git=maker, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="init.defaultBranch", GIT_CONFIG_VALUE_0="main")
        self.guard(path)

    def guard(self, path):
        top = self.g(path, "rev-parse", "--show-toplevel")
        if os.path.realpath(top) != os.path.realpath(path):
            raise RuntimeError(f"top level is {top}, expected {path}")

    def commit(self, repo, msg, day):
        self.guard(repo)
        d = f"2026-01-0{day}T12:00:00Z"
        self.g(repo, "add", "-A")
        self.g(repo, "commit", "-q", "-m", msg, GIT_AUTHOR_DATE=d, GIT_COMMITTER_DATE=d)
        return self.g(repo, "rev-parse", "HEAD")

    def fixture(self, path, fmt=None, maker=None):
        """Three commits on main (MARK = one, two, three), v1.0.0 on the second, a branch `other` (MARK = evil)."""
        self.init(path, fmt, maker)
        for k, v in {**FILES, **self.extra}.items():
            os.makedirs(os.path.dirname(f"{path}/{k}"), exist_ok=True)
            write(f"{path}/{k}", v)
        os.chmod(f"{path}/mark.sh", 0o755)
        ids = {}
        for i, (mark, msg) in enumerate([("one", "feat: one"), ("two", "feat: two"), ("three", "fix: three")], 1):
            write(f"{path}/MARK", mark + "\n")
            ids[mark] = self.commit(path, msg, i)
            if mark == "two":
                self.g(path, "tag", "v1.0.0")
        self.g(path, "checkout", "-q", "-b", "other", "v1.0.0")
        write(f"{path}/MARK", "evil\n")
        ids["evil"] = self.commit(path, "feat: evil", 4)
        self.g(path, "checkout", "-q", "main")
        self.ids = ids
        return ids

    def serve(self, fmt=None):
        """The fixture as a bare repository behind git http-backend on 127.0.0.1."""
        self.fixture(f"{self.w}/src", fmt)
        os.makedirs(f"{self.w}/srv")
        self.bare = f"{self.w}/srv/dep.git"
        self.step(["git", "clone", "-q", "--bare", f"{self.w}/src", self.bare], git="2.98")
        self.gb("config", "uploadpack.allowAnySHA1InWant", "true")
        self.srv = Server(f"{self.w}/srv", "/nonexistent")  # the server must not read the user's git configuration
        return self.ids

    def gb(self, *a):
        """git on the server's bare repository, named explicitly so that safe.bareRepository does not matter."""
        self.step(["git", f"--git-dir={self.bare}", *a], git="2.98")

    def move_tag(self):
        self.gb("tag", "-f", "v1.0.0", "other")

    def close(self):
        if self.srv:
            self.srv.stop()
        shutil.rmtree(self.w, ignore_errors=True)  # box tmpfs only

    # -- terminal programs
    def tui(self, cmd, cwd, keys, name, **extra):
        """Runs a full-screen program at 140x45, sends keys, returns the screen after each key."""
        import pyte

        screen = pyte.Screen(140, 45)
        stream = pyte.ByteStream(screen)
        pid, fd = pty.fork()
        if pid == 0:
            os.chdir(cwd)
            os.execvpe(cmd[0], cmd, self.env(**extra))
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 45, 140, 0, 0))
        raw = b""

        def settle(limit=6.0, quiet=0.9):
            nonlocal raw
            t0 = last = time.time()
            while time.time() - t0 < limit and time.time() - last < quiet:
                r, _, _ = select.select([fd], [], [], 0.1)
                if r:
                    try:
                        b = os.read(fd, 65536)
                    except OSError:
                        return False
                    if not b:
                        return False
                    raw += b
                    # answer the terminal queries that some programs wait for
                    if b"\x1b[6n" in b:
                        os.write(fd, b"\x1b[1;1R")
                    if b"\x1b[c" in b:
                        os.write(fd, b"\x1b[?62;c")
                    try:
                        stream.feed(b)
                    except Exception:
                        pass
                    last = time.time()
            return True

        shots = []
        alive = settle(8.0, 1.5)
        shots.append("\n".join(x.rstrip() for x in screen.display).strip("\n"))
        for k in keys:
            if not alive:
                break
            os.write(fd, k.encode())
            alive = settle()
            shots.append("\n".join(x.rstrip() for x in screen.display).strip("\n"))
        code = None
        if not alive:
            _, st = os.waitpid(pid, 0)
            code = os.waitstatus_to_exitcode(st)
        else:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
        os.close(fd)
        tail = ANSI.sub("", raw.decode("utf8", "replace"))[-600:] if not alive else ""
        self.steps.append({"cmd": self.short(" ".join(cmd)) + f" [keys {keys!r}]", "exit": code if not alive else "still open (as expected)", "screens": [self.short(s) for s in shots], "out": self.short(tail)})
        if not alive and code != 0:
            raise Fail(classify(self.short(tail), code), self.short(quote(tail)))
        while len(shots) < len(keys) + 1:
            shots.append("")
        return shots


class Server:
    def __init__(self, root, home):
        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def go(self):
                path, _, q = self.path.partition("?")
                n = self.headers.get("Content-Length")
                if n is not None:
                    body = self.rfile.read(int(n))
                elif self.headers.get("Transfer-Encoding") == "chunked":
                    body = b""
                    while (size := int(self.rfile.readline().split(b";")[0], 16)) > 0:
                        body += self.rfile.read(size)
                        self.rfile.readline()
                    self.rfile.readline()
                else:
                    body = b""
                env = {"GIT_PROJECT_ROOT": root, "GIT_HTTP_EXPORT_ALL": "1", "PATH_INFO": path, "QUERY_STRING": q, "REQUEST_METHOD": self.command, "CONTENT_TYPE": self.headers.get("Content-Type", ""), "CONTENT_LENGTH": str(len(body)), "HTTP_CONTENT_ENCODING": self.headers.get("Content-Encoding", ""), "GIT_PROTOCOL": self.headers.get("Git-Protocol", ""), "PATH": "/usr/bin", "HOME": home, "REMOTE_ADDR": "127.0.0.1"}
                p = subprocess.run(["/usr/lib/git-core/git-http-backend"], input=body, env=env, capture_output=True)
                head, _, data = p.stdout.partition(b"\r\n\r\n")
                status, hs = 200, []
                for line in head.decode("latin1").split("\r\n"):
                    k, _, v = line.partition(": ")
                    if k.lower() == "status":
                        status = int(v.split()[0])
                    elif k:
                        hs.append((k, v))
                self.send_response(status)
                for k, v in hs:
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)

            do_GET = do_POST = do_HEAD = go

        class S(http.server.ThreadingHTTPServer):
            allow_reuse_address = True
            daemon_threads = True

            def handle_error(self, *a):
                pass

        self.s = S(("127.0.0.1", PORT), H)
        threading.Thread(target=self.s.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    def stop(self):
        self.s.shutdown()
        self.s.server_close()


def write(p, s):
    with open(p, "w") as f:
        f.write(s)


def read(p):
    with open(p, encoding="utf8", errors="replace") as f:
        return f.read()


def classify(txt, code):
    if (isinstance(code, int) and code < 0) or CRASHED.search(txt):
        return "CRASH"
    if code == "timeout":
        return "HANGS"
    return "CLEAR ERROR" if CLEAR.search(txt) else "CONFUSING ERROR"


def quote(txt):
    """The lines a person would read first: those that say error or fatal, else the last ones."""
    ls = [x.strip() for x in txt.splitlines() if x.strip()]
    hit = [x for x in ls if re.search(r"error|fatal|panick|invalid|cannot|could not|couldn't|failed|unknown|unsupported|mismatch|must be", x, re.I)]
    hit = [x + " " + ls[ls.index(x) + 1] if x.endswith(":") and x != ls[-1] else x for x in hit]
    return " / ".join((hit or ls)[-4:])[:600]
