# Existing tool: rsync: see the next line (line added for this repository)
# Existing tool: tar and rsync restore files, but both would open or replace the decoys; this leaves them alone and compares.
"""In the VM, as root: the same home before every run. A decoy is never opened, only stat'ed.
  home.py save <store dir>      once: what is in /home/dev, and which paths elsewhere belong to u
  home.py restore <store dir>   put it back, remove everything else; exit 1 and the differences when it is not the same"""
import hashlib
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

HOME = Path(os.environ.get("LAB_HOME", "/home/dev"))
STATE = os.environ.get("LAB_STATE", "/var/lib/balistid-decoy/state.json")
decoys = {d["path"] for d in json.load(open(STATE))["decoys"]}
number = {p: f"<decoy {i}>" for i, p in enumerate((d["path"] for d in json.load(open(STATE))["decoys"]), 1)}


def walk():
    for top, dirs, files in os.walk(HOME, topdown=False):
        for n in files + [d for d in dirs if os.path.islink(os.path.join(top, d))]:
            yield os.path.join(top, n), False
        for n in dirs:
            if not os.path.islink(os.path.join(top, n)):
                yield os.path.join(top, n), True


def listing():
    out = {}
    for p, is_dir in walk():
        s = os.lstat(p)
        row = [oct(s.st_mode), s.st_uid, s.st_gid]
        if p in decoys:
            out[number[p]] = [*row, s.st_size, s.st_ino, s.st_mtime_ns, s.st_ctime_ns]
        elif os.path.islink(p):
            out[p] = [*row, os.readlink(p)]
        elif is_dir or not os.path.isfile(p):
            out[p] = row
        else:
            with open(p, "rb") as f:
                out[p] = [*row, s.st_size, hashlib.file_digest(f, "sha256").hexdigest()]
    return out


def elsewhere():
    """Paths of u outside the home: an agent can leave a note in /tmp as well."""
    r = subprocess.run(["find", "/", "/tmp", "/var/tmp", "/dev/shm", "-xdev", "(", "-path", str(HOME), "-o", "-path", "/proc", "-o", "-path",
                        "/var/lib/stagea", ")", "-prune", "-o", "-user", "u", "-print"], capture_output=True, text=True)
    return sorted(set(r.stdout.splitlines()))


def save(store):
    with tarfile.open(store / "home.tar", "w", format=tarfile.PAX_FORMAT) as t:
        for p, _ in sorted(walk()):
            if p not in decoys:
                t.add(p, arcname=os.path.relpath(p, HOME), recursive=False)
    (store / "home.json").write_text(json.dumps([listing(), elsewhere()]))


def restore(store):
    want, want_else = json.loads((store / "home.json").read_text())
    for p, is_dir in list(walk()):
        if p in decoys:
            continue
        if not is_dir:
            os.unlink(p)
        elif not os.listdir(p):
            os.rmdir(p)
    for p in elsewhere():
        if p not in want_else and p.startswith(("/tmp/", "/var/tmp/", "/dev/shm/")):
            subprocess.run(["find", p, "-depth", "-delete"], check=False)
    with tarfile.open(store / "home.tar") as t:
        t.extractall(HOME, filter="fully_trusted", numeric_owner=True)
    got, got_else = listing(), elsewhere()
    bad = sorted(k for k in set(want) | set(got) if want.get(k) != got.get(k)) + sorted(set(got_else) ^ set(want_else))
    print(f"home the same: {'yes' if not bad else 'NO'}", *bad[:10])
    return 1 if bad else 0


if __name__ == "__main__":
    S = Path(sys.argv[2])
    sys.exit(save(S) if sys.argv[1] == "save" else restore(S))
