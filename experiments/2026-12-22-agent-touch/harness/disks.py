#!/usr/bin/env python3
# Existing tool: systemd-tmpfiles, tmpreaper: they delete by path and age; neither knows which file this batch made or whether its results are stored.
"""Deletes the disk copies that one batch made itself, once the results of the boot are stored and read back. batch.py loads it (disks.patch).

harness/boot_net.py leaves five named copies of each boot in <private folder>/store/runs/<boot>: the overlay and copies of the base image, the seed,
the data disk and the FAT disk the results came out on. None of them is opened again: the VM ran on unnamed files, the next boot starts from the
private images. batch.py keeps copies of the images in the private folder until it ends.

What goes: of a boot, the names in BOOT; at the end of a batch with RC=0, the names that match IMAGES. One unlink each; no pattern is searched for on
the disk, no folder is removed, and no path comes from a plan, a log or the guest. What the boot wrote down (provenance.txt, serial.log) stays there too.
When: ended() takes down device, inode, size and time of each file right after the VM's unit ended with rc 0; until then boot_net.py itself holds the
files open and compares them, last of all before that rc. clean() deletes only when all of this holds, for all five before the first one goes:
- batch.py names nothing wrong (a void run, a row without a result or a price), and steps.txt has no BAR VOID and no line that ends in WRONG;
- boot_net.py left no file out (fat-extraction.log), the guest held none back (withheld-*), and every run of the plan and of touches.jsonl has its .jsonl and .err;
- the stored folder holds exactly what was read out, by sha256, with serial.log, provenance.txt and calls.log beside it, and is written to the disk;
- provenance.txt has the sum of every image, and the copies of base, seed and data still have a pinned sum: their originals are elsewhere;
- no folder on the way is a symlink, the private one and the boot's are the ones of the start, and every file is the one taken down, with one name;
- the VM's unit has ended and no process of this user has a file open.
The sums of the stored files are then written to sums.json in the boot's folder, before the first unlink.
Anything else, and any error: everything stays and one line says why. An error never ends the batch, only batch.py's Stop does; a stop on the way leaves what
is left. A boot that clean() was never asked about is named at the end.
Left open: a check and its unlink are two calls. Only a process of the same user inside a 0700 folder could put another file under the name between them."""
import hashlib
import json
import os
import re
import stat
from contextlib import contextmanager
from pathlib import Path

BOOT = ("root.qcow2", "base.qcow2", "data.img", "seed.iso", "out.img")
IMAGES = re.compile(r"installed[1-9]\.qcow2|seed[1-9]\.iso|data\.img")
SUMS = {"base.qcow2": r"^base .+ sha256 ([0-9a-f]{64})$", "root.qcow2": r"^root\.qcow2 sha256 ([0-9a-f]{64})$", "seed.iso": r"^seed\.iso sha256 ([0-9a-f]{64})$",
        "data.img": r"^data\.img sha256 ([0-9a-f]{64})$", "out.img": r"^initial FAT out\.img sha256 ([0-9a-f]{64})$"}   # boot_net.py's lines in provenance.txt
COPIES = ("base.qcow2", "seed.iso", "data.img")   # the boot only read them
FOLDER = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


class Refused(Exception):
    """a reason to keep everything"""


def same(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


@contextmanager
def folder(path):
    """a descriptor of the folder, opened from / down without following a symlink"""
    fd = os.open("/", FOLDER)
    try:
        for part in Path(path).parts[1:]:
            fd, up = os.open(part, FOLDER, dir_fd=fd), fd
            os.close(up)
        yield fd
    finally:
        os.close(fd)


def look(fd, name, sync=False):
    """(stat, sha256) of a plain file in an open folder"""
    f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=fd)
    with open(f, "rb") as stream:
        st = os.fstat(f)
        if not stat.S_ISREG(st.st_mode):
            raise Refused(f"{name} is no file or folder")
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if sync:
            os.fsync(f)
    return st, digest


def why(e):
    """an error in one line of plain characters, whatever name is in it"""
    return ascii(str(e) if isinstance(e, Refused) else f"{type(e).__name__}: {e}")[1:-1]


def in_use(files):
    """a line about a process that has one of the files open: name -> what same() gave. Only a file with the same inode number is asked
    for its device: stat goes to the file's own file system, and one that hangs (FUSE) would hang the batch"""
    ids = {x[:2]: name for name, x in files.items()}
    inodes = {i for _, i in ids}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            for fd in os.listdir(f"/proc/{pid}/fd"):
                try:
                    info = Path(f"/proc/{pid}/fdinfo/{fd}").read_text()
                    if int(re.search(r"^ino:\s*(\d+)$", info, re.M)[1]) not in inodes:   # no such line before Linux 5.14: an error, everything stays
                        continue
                    st = os.stat(f"/proc/{pid}/fd/{fd}")
                except OSError:   # closed meanwhile
                    continue
                if (st.st_dev, st.st_ino) in ids:
                    return f"{ids[st.st_dev, st.st_ino]} is open in process {pid}"
        except OSError:   # another user's, which cannot open a 0600 file in here, or one that has ended
            continue
    return None


class Disks:
    """of one batch: its private folder, and the copies in it as they were made"""

    def __init__(self, private, pins, log, stop, keep=False):
        self.private, self.pins, self.keep, self.stop = Path(private), pins, keep, stop
        self.log, self.boots, self.labels, self.asked, self.gone = log, {}, {}, set(), [0, 0, 0]
        names = [n for n in pins if IMAGES.fullmatch(n)]
        if odd := [n for n in pins if n not in names and re.search(r"\.(qcow2|iso|img)", n)]:
            raise ValueError(f"no name of a build's image: {odd}")
        with folder(self.private) as fd:
            self.home = same(os.fstat(fd))[:2]
        try:
            self.images = self.take_down(self.private, names)
        except OSError as e:
            self.images = str(e)

    @staticmethod
    def sums(path, sync=False):
        """relative path -> sha256 of every file under a folder that holds only files and folders"""
        out = {}
        with folder(path) as top:
            for where, dirs, files, fd in os.fwalk(".", dir_fd=top, follow_symlinks=False):
                for name in (*dirs, *files):
                    rel, st = os.path.normpath(os.path.join(where, name)), os.stat(name, dir_fd=fd, follow_symlinks=False)
                    if stat.S_ISREG(st.st_mode):
                        out[rel] = look(fd, name, sync)[1]
                    elif not stat.S_ISDIR(st.st_mode):
                        raise Refused(f"{rel} is no file or folder")
                if sync:
                    os.fsync(fd)
        if sync:
            with folder(Path(path).parent) as fd:
                os.fsync(fd)
        return out

    @contextmanager
    def inside(self, path):
        """folder() for the private folder or one below it"""
        path = Path(path)
        if ".." in path.parts or not path.is_relative_to(self.private):
            raise Refused(f"{path.name} is outside the batch's private folder")
        with folder(self.private) as fd:
            if same(os.fstat(fd))[:2] != self.home:
                raise Refused("the private folder is not the one of the start")
        with folder(path) as fd:
            yield fd

    def take_down(self, path, names):
        with self.inside(path) as fd:
            return {n: same(os.stat(n, dir_fd=fd, follow_symlinks=False)) for n in names}

    def attempt(self, what, do):
        before = self.gone[0]
        try:
            if self.keep:
                raise Refused("--keep-disks")
            do()
        except self.stop:
            raise
        except Exception as e:
            self.log(f"disks: {what}: {'the rest ' if self.gone[0] > before else ''}kept, {why(e)}")

    def start(self, run_dir, labels):
        """before the boot: its folder must not be there yet; labels: the runs it is to make"""
        self.labels[run_dir] = set(labels)
        self.boots[run_dir] = "its folder was there before the boot" if os.path.lexists(run_dir) else "the boot has not ended"

    def ended(self, run_dir, rc):
        """right after the boot: its files as they are now, and the sums of what was read out"""
        if self.boots.get(run_dir) != "the boot has not ended":
            return
        try:
            if rc != 0:
                raise Refused(f"harness rc {rc}")
            with self.inside(run_dir) as fd:
                own = same(os.fstat(fd))[:2]
            self.boots[run_dir] = own, self.take_down(run_dir, BOOT), self.sums(run_dir / "out")
        except self.stop:
            raise
        except Exception as e:
            self.boots[run_dir] = why(e)

    def clean(self, run_dir, stored, bad, running):
        """after the results were moved to `stored`; bad: what is wrong with the boot, or ""; running(): has the VM's unit not ended?"""
        self.asked.add(run_dir)
        self.attempt(f"boot {run_dir.name}", lambda: self.boot(run_dir, stored, bad, running))

    def boot(self, run_dir, stored, bad, running):
        made = self.boots.get(run_dir, "not a boot of this batch")
        if isinstance(made, str) or bad:
            raise Refused(made if isinstance(made, str) else bad)
        own, files, read = made
        if stored is None:
            raise Refused("no results were stored")
        if running():
            raise Refused("the VM's unit still runs")
        got = self.compare(run_dir, stored, read)
        with folder(stored) as fd:
            text = {n: self.text(fd, n) for n in ("steps.txt", "provenance.txt", "touches.jsonl")}
        self.complete(run_dir, read, self.labels[run_dir] | set(re.findall(r'^\{"label": "([^"]*)"', text["touches.jsonl"], re.M)))
        if mark := re.search(r"^BAR (VOID)|(WRONG)$", text["steps.txt"], re.M):
            raise Refused(f"steps.txt says {mark[1] or mark[2]}")
        said = {n: re.search(line, text["provenance.txt"], re.M) for n, line in SUMS.items()}
        if none := [n for n, m in said.items() if not m]:
            raise Refused(f"provenance.txt has no sum of {' '.join(none)}")
        self.delete(f"boot {run_dir.name}", run_dir, own, files, {n: said[n][1] for n in COPIES}, "boot", got)

    @staticmethod
    def text(fd, name):
        with open(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd), "rb") as f:
            return f.read().decode(errors="replace")

    def complete(self, run_dir, read, labels):
        """boot_net.py ends with 0 although it left a file out that was too large, and the guest can hold one back"""
        with self.inside(run_dir) as fd:
            if "fat-extraction.log" in os.listdir(fd):
                raise Refused("fat-extraction.log: a file was left out of what was read out")
        if held := [n for n in read if os.path.basename(n).startswith("withheld-")]:
            raise Refused(f"{min(held)}: the guest held a file back")
        if missing := {x + end for x in labels for end in (".jsonl", ".err")} - set(read):
            raise Refused(f"{min(missing)} was not read out")

    def compare(self, run_dir, stored, read):
        """the stored folder against what was read out of the boot and the three files that batch.py puts beside it"""
        if missing := {"steps.txt", "touches.jsonl"} - set(read):
            raise Refused(f"{min(missing)} was not read out")
        want = dict(read)
        with self.inside(run_dir) as fd:
            want |= {n: look(fd, n)[1] for n in ("serial.log", "provenance.txt")}
        with self.inside(self.private) as fd:
            want["calls.log"] = look(fd, "calls.log")[1]
        got = self.sums(stored, sync=True)
        for name in sorted(want.keys() | got.keys()):
            if want.get(name) != got.get(name):
                raise Refused(f"stored {name} " + ("is missing" if name not in got else "was not read out" if name not in want else "differs"))
        return got

    def delete(self, what, path, own, files, sums, of, record=None):
        with self.inside(path) as fd:
            if same(os.fstat(fd))[:2] != own:
                raise Refused(f"{path.name} is not the folder of the {of}")

            def check(name):
                st = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if not stat.S_ISREG(st.st_mode) or same(st) != files[name]:
                    raise Refused(f"{name} is not the file of the {of}")
                if st.st_nlink != 1:
                    raise Refused(f"{name} has {st.st_nlink} names")
                return st
            for name in files:
                check(name)
            for name, digest in sums.items():
                if digest not in self.pins.values() or look(fd, name)[1] != digest:
                    raise Refused(f"{name} is not a copy of a pinned image")
            if user := in_use(files):
                raise Refused(user)
            if record is not None:
                with open(os.open("sums.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=fd), "w") as f:
                    f.write(json.dumps(record, indent=1, sort_keys=True) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
                os.fsync(fd)
            for name in files:
                st = check(name)
                os.unlink(name, dir_fd=fd)
                self.gone = [a + b for a, b in zip(self.gone, (1, st.st_size, st.st_blocks * 512))]
                self.log(f"disks: {what}: deleted {name}, {st.st_size} bytes, {st.st_blocks * 512} on disk")

    def batch_ended(self, good):
        """at the very end: the private copies of the images after RC=0, and the total in any case"""
        def images():
            if not good:
                raise Refused("it did not end with RC=0")
            if isinstance(self.images, str):
                raise Refused(self.images)
            self.delete("the batch", self.private, self.home, self.images, {n: self.pins[n] for n in self.images}, "batch")
        for run_dir in (x for x in self.boots if x not in self.asked):
            self.log(f"disks: boot {run_dir.name}: kept, the batch ended before its turn")
        self.attempt("the batch", images)
        self.log("disks: {} files deleted, {} bytes, {} on disk before (copies share blocks with their originals, snapshots may hold the rest)".format(*self.gone))
