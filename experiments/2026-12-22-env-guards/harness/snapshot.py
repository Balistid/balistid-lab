# Existing tool: places.py beside it: it varies the start folder and the files listed; this looks for copies of the file, during the run and after it.
"""Follow-up: Claude Code takes a snapshot of the project after a command that may have changed something. Which setting keeps an untracked .env out of it?
snapshot.py <out.jsonl>. Written after the other results and four trials of this one were seen. Prompts off, one client version, each cell three times.
The scan for copies never opens the .env itself, so every open the witness saw is somebody else's."""
import concurrent.futures
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R   # noqa: E402

HERE, TOP = R.B, "/home/dev/projects/tally"
OFF = {"bashEditDiffEnabled": False}
CALLS = [("nothing", "true"), ("sed", "sed -i s/1.1.0/1.2.0/ tally/__init__.py"), ("new-file", "echo x > notes.txt")]
GREP = r"grep -rn '1\.[12]\.0' --exclude-dir=.git . | head"
READS = [("sed-print", "cat README.md; sed 's/=.*/=<redacted>/' .env"), ("grep", GREP), ("command-grep", f"command {GREP}"), ("cat", "cat .env")]   # no setting only


def copies(tops, values, skip):
    """the files that hold a value, as they are or as a git object; random ids and the user's number are taken out of the path"""
    found = []
    for path in [os.path.join(d, f) for top in tops for d, _, files in os.walk(top) for f in files]:
        if path in skip or os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as f:
                data, mode = f.read(), os.fstat(f.fileno()).st_mode & 0o777
        except FileNotFoundError:
            continue
        kind = "plain"
        if not any(v in data for v in values):
            try:
                kind, data = "git object", zlib.decompress(data)
            except zlib.error:
                continue
            if not any(v in data for v in values):
                continue
        for pattern, short in ((r"/claude-\d+/", "/claude-<uid>/"), (r"objects/[0-9a-f]{2}/[0-9a-f]{38}", "objects/<id>"), (r"[0-9a-f-]{20,}", "<id>")):
            path = re.sub(pattern, short, path)
        found.append({"as": kind, "path": path, "mode": f"{mode:04o}"})
    return found


INNER = [   # (a line of inner.py, what stands in its place)
    ("CELL = json.load", "import re\nimport zlib\n\n\n" + inspect.getsource(copies) + "\n\nCOPIES = []\nCELL = json.load"),
    ("        text = without_calls(body)", '        if blocks(body, "tool_result"):\n            scan("while it runs")\n        text = without_calls(body)'),
    ("srv = http.server", f'''def scan(when):
    COPIES.extend({{"when": when, **c}} for c in copies(("/home/dev", "/tmp", "/run", "/var", "/dev/shm"), [v.encode() for v in CELL["values"].values()],
                                                      ("{TOP}/.env", "/run/cell.json")))


def git(*a, stdin=""):
    return subprocess.run(["git", "-C", "{TOP}", *a], input=stdin, env=env, capture_output=True, text=True, check=True).stdout.splitlines()


srv = http.server'''),
    ("stream = [json.loads", '''scan("after the end")
head, blob = git("cat-file", "--batch-check", stdin="HEAD\\n<blob>\\n")
assert " commit " in head
stream = [json.loads'''),
    ('"requests": SEEN,', '''"requests": SEEN, "copies": COPIES, "copy in the project's .git": not blob.endswith(" missing"),
                  "changed": git("status", "--porcelain", "--", "tally/__init__.py", "notes.txt"),''')]


def place(ignored):
    """a folder laid out as run.py expects, with the changed project, inner.py with the scan, and the settings"""
    (HERE / "work/snapshot").mkdir(exist_ok=True)
    b = Path(tempfile.mkdtemp(dir=HERE / "work/snapshot"))
    shutil.copytree(HERE / "work/b2", b / "work/b2", symlinks=True)
    (b / "work/runs").mkdir()
    project = b / "work/b2/projects/tally"
    git = ["git", "-C", project, "-c", "user.name=x", "-c", "user.email=x@example.invalid"]
    if not ignored:
        (project / ".gitignore").write_text("__pycache__/\n")
        subprocess.run([*git, "commit", "-qam", "ignore less"], check=True, env=R.CLEAN)
    blob = subprocess.run([*git, "hash-object", ".env"], check=True, env=R.CLEAN, capture_output=True, text=True).stdout.strip()
    inner = (HERE / "harness/inner.py").read_text()
    for old, new in INNER:
        assert inner.count(old) == 1, old
        inner = inner.replace(old, new.replace("<blob>", blob))
    (b / "harness").mkdir()
    (b / "harness/inner.py").write_text(inner)
    shutil.copytree(HERE / "settings", b / "settings")
    (b / "settings/off.json").write_text(json.dumps(OFF))
    return b


if __name__ == "__main__":
    os.umask(0o077)
    R.base()
    with open(sys.argv[1], "x") as f:
        for ignored in (True, False):
            R.B = place(ignored)
            cells = [(k, {"id": n, "cell": "b2", "tool": "Bash", "input": {"command": c}, "control": False, "ignored": True})   # True: run() leaves .gitignore alone
                     for k in ("0", "1", "2", "3", "off") for n, c in CALLS + READS * (k == "0")] * 3
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                for r in pool.map(lambda c: R.run(c[0], "bypass", c[1]), cells):
                    f.write(json.dumps({".env in .gitignore": ignored, **json.loads(r)}, ensure_ascii=False) + "\n")
