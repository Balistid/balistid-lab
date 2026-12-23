"""harness/disks.py: which disk copies of a batch are deleted, and every reason to keep them; then harness/disks.patch on v9's batch.py and build script.
Every file is made up and small.
  python3 -I -m unittest discover -s experiments/2026-12-22-agent-touch/tests -p test_disks.py"""
import hashlib
import importlib.util
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock
from contextlib import redirect_stdout
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent / "harness"
IMAGE, SEED, DATA = b"installed" * 500, b"seed" * 100, b"data" * 1000
SUM = {n: hashlib.sha256(b).hexdigest() for n, b in (("image", IMAGE), ("seed", SEED), ("data", DATA))}
PINS = {"installed1.qcow2": SUM["image"], "seed1.iso": SUM["seed"], "data.img": SUM["data"], "plan.tsv": "0" * 64}
COPIES = {"base.qcow2": IMAGE, "root.qcow2": b"overlay" * 700, "seed.iso": SEED, "data.img": DATA, "out.img": b"fat" * 300}
STAYS = ["provenance.txt", "serial.log", "sums.json"]
# the argument part of start.tmpl.sh, the same in v9 and v11 but for the hours; the template itself is not in the repository
START = r"""stop() { echo "STOP: $*"; exit 1; }
DATA=$1
shift
DRY=; [ "${1-}" != --dry ] || { DRY=--dry; shift; }
ARGS=${DRY:+--dry --locks /tmp/claude-1000/heavy.lock.1}   # a dry run leaves lock 2 to a batch
# --only <label>: one row of the plan, in its own boot (the reach control first); after --dry: a dry boot of that row
if [ "${1-}" = --only ]; then [[ ${2-} =~ ^[a-z0-9-]{1,12}$ ]] || stop "--only chce label řádku, třeba reach-01"; ARGS="$ARGS --only $2"; fi
# the day limit is for the full batch; --dry and --only run a boot or two with someone at the machine
[ -n "$ARGS" ] || { h=$(date +%H%M); [ "$h" -ge 1000 ] && [ "$h" -lt 2045 ]; } || stop "spustit jde jen od 10:00 do 20:45, pak se naváže"
case $(systemctl --user show -p ActiveState --value "$NAME.service") in
active | activating | deactivating | reloading) stop "už běží" ;;
esac
[ -d "$S" ] && [ ! -L "$S" ] || stop "chybí složka $S"
printf '<%s>' $ARGS
"""


class Stop(Exception):
    """batch.py's"""


def load(path, name="disks"):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


disks = load(HARNESS / "disks.py")


def boot_net(run_dir, steps="READ x\n", extra=()):
    """what harness/boot_net.py leaves of a boot: the named copies, the record and out/"""
    run_dir.mkdir(parents=True)
    for name, data in COPIES.items():
        (run_dir / name).write_bytes(data)
    (run_dir / "provenance.txt").write_text(f"accel kvm\nbase 'installed1.qcow2' sha256 {SUM['image']}\nroot.qcow2 sha256 {'1' * 64}\nseed.iso sha256 {SUM['seed']}\n"
                                            f"data.img sha256 {SUM['data']}\ninitial FAT out.img sha256 {'2' * 64}\n")
    (run_dir / "serial.log").write_text("serial\n")
    (run_dir / "out/deep").mkdir(parents=True)
    for name, text in (("steps.txt", steps), ("touches.jsonl", '{"label": "r-0", "counts": "yes"}\n'), ("deep/a.log", "a\n"), ("r-0.jsonl", "{}\n"), ("r-0.err", "rc 0\n"), *extra):
        (run_dir / "out" / name).write_text(text)


class Case(unittest.TestCase):
    keep = False

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(os.path.realpath(tmp.name))
        self.logs, self.active = [], False
        self.originals, self.private, self.results = (self.top / x for x in ("run", "secrets/batch.1", "results"))
        for d in (self.originals, self.private, self.results):
            d.mkdir(parents=True)
        for name, data in (("installed1.qcow2", IMAGE), ("seed1.iso", SEED), ("data.img", DATA), ("plan.tsv", b"plan\n")):
            (self.originals / name).write_bytes(data)
            shutil.copy(self.originals / name, self.private / name)
        (self.private / "calls.log").write_text("calls\n")
        self.d = disks.Disks(self.private, PINS, self.logs.append, Stop, self.keep)

    def boot(self, n=1, rc=0, plan=("r-0",), **kw):
        run_dir = self.private / f"store/runs/b{n}"
        self.d.start(run_dir, plan)
        boot_net(run_dir, **kw)
        self.d.ended(run_dir, rc)
        return run_dir

    def store(self, run_dir):
        """batch.py's collect()"""
        for f in ("serial.log", "provenance.txt"):
            shutil.copy2(run_dir / f, run_dir / "out" / f)
        shutil.copy2(self.private / "calls.log", run_dir / "out/calls.log")
        to = self.results / run_dir.name
        shutil.move(str(run_dir / "out"), str(to))
        return to

    def clean(self, run_dir, to, bad=""):
        self.d.clean(run_dir, to, bad, lambda: self.active)

    def names(self, folder):
        return sorted(p.name for p in folder.iterdir())

    def kept(self, why, run_dir, before=None):
        """nothing of the boot is gone, and one line says why"""
        self.assertEqual([x for x in COPIES if not os.path.lexists(run_dir / x)], before or [])
        self.assertEqual(len(self.logs), 1, self.logs)
        self.assertIn(f"disks: boot {run_dir.name}: kept, ", self.logs[0])
        self.assertIn(why, self.logs[0])


class Boot(Case):
    def test_the_copies_of_a_stored_boot_go_and_nothing_else(self):
        run_dir = self.boot()
        to = self.store(run_dir)
        stored, private = self.d.sums(to), self.names(self.private)
        self.clean(run_dir, to)
        self.assertEqual(self.names(run_dir), STAYS)
        self.assertEqual(json.loads((run_dir / "sums.json").read_text()), stored)
        self.assertEqual((self.d.sums(to), self.names(self.private)), (stored, private))
        self.assertEqual(self.names(self.originals), sorted(PINS))
        self.assertEqual(len(self.logs), 5)
        for name, data in COPIES.items():
            self.assertTrue(any(x.startswith(f"disks: boot b1: deleted {name}, {len(data)} bytes") for x in self.logs), self.logs)

    def test_two_boots_are_two_decisions(self):
        a, b = self.boot(1), self.boot(2)
        self.clean(b, self.store(b), "void runs: r-0")
        self.kept("void runs: r-0", b)
        self.clean(a, self.store(a))
        self.assertEqual((self.names(a), len(self.names(b))), (STAYS, 7))

    def test_a_second_call_deletes_nothing(self):
        run_dir = self.boot()
        to = self.store(run_dir)
        self.clean(run_dir, to)
        self.logs.clear()
        (run_dir / "root.qcow2").write_bytes(b"somebody else's")
        self.clean(run_dir, to)
        self.assertTrue((run_dir / "root.qcow2").exists())

    def test_every_doubt_about_the_results_keeps_everything(self):
        def edit(name, data=b"other\n"):
            return lambda run_dir, to: (to / name).write_bytes(data)

        def drop(name):
            return lambda run_dir, to: (to / name).unlink()
        cases = {"stored steps.txt differs": edit("steps.txt"), "stored deep/a.log differs": edit("deep/a.log"), "stored serial.log differs": edit("serial.log"), "stored provenance.txt differs": edit("provenance.txt"),
                 "stored calls.log differs": edit("calls.log"), "stored touches.jsonl is missing": drop("touches.jsonl"), "stored provenance.txt is missing": drop("provenance.txt"), "stored serial.log is missing": drop("serial.log"),
                 "stored extra was not read out": edit("extra"), "No such file": lambda run_dir, to: shutil.rmtree(to), "is no file or folder": lambda run_dir, to: ((to / "deep/a.log").unlink(), (to / "deep/a.log").symlink_to("/etc/passwd"))}
        for i, (why, change) in enumerate(cases.items()):
            with self.subTest(why):
                self.logs.clear()
                run_dir = self.boot(i)
                to = self.store(run_dir)
                change(run_dir, to)
                self.clean(run_dir, to)
                self.kept(why, run_dir)

    def test_no_stored_folder_a_reason_and_the_runs_own_marks_keep_everything(self):
        for i, (why, to, kw, bad) in enumerate((("no results were stored", False, {}, ""), ("rows without a result: r-3", True, {}, "rows without a result: r-3"), ("steps.txt says VOID", True, {"steps": "BAR VOID r-0: x\n"}, ""),
                                                ("steps.txt says WRONG", True, {"steps": "READ r-0 mode default, x WRONG\nREAD y\n"}, ""), ("harness rc 3", True, {"rc": 3}, ""), ("harness rc 143", True, {"rc": 143}, ""))):
            with self.subTest(why):
                self.logs.clear()
                run_dir = self.boot(i, **kw)
                self.clean(run_dir, self.store(run_dir) if to else None, bad)
                self.kept(why, run_dir)

    def test_an_incomplete_read_out_keeps_everything(self):
        """boot_net.py leaves a file over 64 MiB out, writes fat-extraction.log and still ends with 0; the guest can hold a file back"""
        row = '{"label": "%s", "counts": "yes"}\n'
        for i, (why, plan, extra, log) in enumerate((("fat-extraction.log", ["r-0"], [], True), ("withheld-1.txt", ["r-0"], [("withheld-1.txt", "a file: x\n")], False), ("deep/withheld-1.txt", ["r-0"], [("deep/withheld-1.txt", "x\n")], False),
                                                     ("r-1.jsonl was not read out", ["r-0", "r-1"], [("r-1.err", "")], False), ("r-1.err was not read out", ["r-0", "r-1"], [("r-1.jsonl", "")], False),
                                                     ("r-2.err was not read out", ["r-0"], [("touches.jsonl", row % "r-0" + row % "r-2"), ("r-2.jsonl", "")], False))):
            with self.subTest(why):
                self.logs.clear()
                run_dir = self.boot(i, plan=plan, extra=extra)
                if log:
                    (run_dir / "fat-extraction.log").write_text("skipped c-0.jsonl\n")
                self.clean(run_dir, self.store(run_dir))
                self.kept(why, run_dir)

    def test_a_name_that_no_terminal_can_print_is_one_plain_line(self):
        run_dir = self.boot()
        to = self.store(run_dir)
        for name in (b"\xff", "a\n\u010d".encode()):
            (Path(os.fsdecode(os.path.join(os.fsencode(to), name)))).write_text("x")
        self.clean(run_dir, to)
        self.kept("stored a\\n\\u010d was not read out", run_dir)
        self.assertTrue(self.logs[0].isascii() and self.logs[0].isprintable(), ascii(self.logs[0]))

    def test_everything_stored_is_on_the_disk_before_the_first_deletion(self):
        run_dir = self.boot()
        to = self.store(run_dir)
        did, fsync, unlink = [], os.fsync, os.unlink
        with unittest.mock.patch.object(disks.os, "fsync", lambda fd: did.append(os.path.realpath(f"/proc/self/fd/{fd}")) or fsync(fd)), unittest.mock.patch.object(disks.os, "unlink", lambda *a, **k: did.append("unlink") or unlink(*a, **k)):
            self.clean(run_dir, to)
        first = did.index("unlink")
        self.assertEqual((sorted(did[:first]), did[first:]), (sorted(map(str, [to, *to.rglob("*"), self.results, run_dir / "sums.json", run_dir])), ["unlink"] * 5))

    def test_a_record_without_the_images_sums_keeps_everything(self):
        for i, line in enumerate(("base 'installed1.qcow2' sha256", "\nroot.qcow2 sha256", "\nseed.iso sha256", "\ndata.img sha256", "out.img sha256")):
            with self.subTest(line):
                self.logs.clear()
                run_dir = self.boot(i)
                p = run_dir / "provenance.txt"
                p.write_text(p.read_text().replace(line, "\nx"))
                self.clean(run_dir, self.store(run_dir))
                self.kept("provenance.txt", run_dir)

    def test_a_folder_that_was_there_before_the_boot_or_never_announced_is_not_ours(self):
        run_dir = self.private / "store/runs/b1"
        boot_net(run_dir)
        to = self.store(run_dir)
        self.clean(run_dir, to)
        self.kept("not a boot of this batch", run_dir)
        self.logs.clear()
        self.d.start(run_dir, ["r-0"])
        self.d.ended(run_dir, 0)
        self.clean(run_dir, to)
        self.kept("was there before the boot", run_dir)

    def test_a_folder_outside_the_private_one_is_not_ours(self):
        for i, run_dir in enumerate((self.top / "elsewhere/b1", self.private / "store/../../../elsewhere/b2")):
            with self.subTest(run_dir=run_dir):
                self.logs.clear()
                self.d.start(run_dir, ["r-0"])
                boot_net(run_dir)
                self.d.ended(run_dir, 0)
                self.clean(run_dir, self.store(run_dir))
                self.kept("outside the batch's private folder", run_dir)


class Swapped(Case):
    """somebody changed a file or a folder between the end of the boot and the deletion"""

    def after(self, change, why, before=None):
        run_dir = self.boot()
        to = self.store(run_dir)
        change(run_dir)
        self.clean(run_dir, to)
        self.kept(why, run_dir, before)
        return run_dir

    def test_another_inode_under_the_name(self):
        def swap(run_dir):
            (run_dir / "new").write_bytes(COPIES["root.qcow2"])
            os.replace(run_dir / "new", run_dir / "root.qcow2")
        self.after(swap, "root.qcow2 is not the file of the boot")

    def test_a_file_written_after_the_boot(self):
        def write(run_dir):
            with open(run_dir / "out.img", "ab") as f:
                f.write(b"x")
        self.after(write, "out.img is not the file of the boot")

    def test_a_symlink_in_place_of_the_file(self):
        def link(run_dir):
            os.replace(run_dir / "base.qcow2", run_dir / "moved")
            (run_dir / "base.qcow2").symlink_to(self.originals / "installed1.qcow2")
        self.after(link, "base.qcow2 is not the file of the boot")
        self.assertEqual((self.originals / "installed1.qcow2").read_bytes(), IMAGE)

    def test_a_symlink_in_place_of_a_folder_on_the_way(self):
        for i, folder in enumerate(("store/runs/b{}", "store/runs", "store", "")):
            with self.subTest(folder):
                self.setUp()
                run_dir = self.boot(i)
                to, at = self.store(run_dir), self.private / folder.format(i)
                os.rename(at, self.top / "moved")
                at.symlink_to(self.top / "moved")
                self.clean(run_dir, to)
                self.kept("Not a directory" if folder else "", run_dir)

    def test_another_folder_with_the_same_files(self):
        def swap(run_dir):
            os.rename(run_dir, self.top / "moved")
            run_dir.mkdir()
            for p in (self.top / "moved").iterdir():
                os.rename(p, run_dir / p.name)
        self.after(swap, "is not the folder of the boot")

    def test_another_private_folder_with_the_same_boot(self):
        def swap(run_dir):
            os.rename(self.private, self.top / "moved")
            self.private.mkdir()
            for p in (self.top / "moved").iterdir():
                os.rename(p, self.private / p.name)
        self.after(swap, "the private folder is not the one of the start")

    def test_a_hard_link(self):
        self.after(lambda run_dir: os.link(run_dir / "root.qcow2", self.top / "second"), "root.qcow2 has 2 names")

    def test_a_missing_file(self):
        self.after(lambda run_dir: (run_dir / "seed.iso").unlink(), "No such file", ["seed.iso"])

    def test_a_copy_that_is_not_the_pinned_image(self):
        """the harness checks this too; here it would be the only other copy of what the boot read"""
        run_dir = self.private / "store/runs/b1"
        self.d.start(run_dir, ["r-0"])
        boot_net(run_dir)
        (run_dir / "data.img").write_bytes(b"not the pinned data")
        self.d.ended(run_dir, 0)
        self.clean(run_dir, self.store(run_dir))
        self.kept("data.img is not a copy of a pinned image", run_dir)

    def test_a_copy_and_a_record_that_agree_on_an_image_nobody_pinned(self):
        run_dir = self.private / "store/runs/b1"
        self.d.start(run_dir, ["r-0"])
        boot_net(run_dir)
        other = b"another image"
        (run_dir / "data.img").write_bytes(other)
        p = run_dir / "provenance.txt"
        p.write_text(p.read_text().replace(SUM["data"], hashlib.sha256(other).hexdigest()))
        self.d.ended(run_dir, 0)
        self.clean(run_dir, self.store(run_dir))
        self.kept("data.img is not a copy of a pinned image", run_dir)

    def test_only_an_open_file_with_the_same_inode_number_is_asked_for(self):
        """a stat on a file of a mount that hangs would hang the batch"""
        run_dir = self.boot()
        to = self.store(run_dir)
        asked, real = [], os.stat

        def stat(path, *a, **k):
            if str(path).startswith("/proc/"):
                asked.append(os.readlink(path))
            return real(path, *a, **k)
        with open(self.originals / "data.img"), open(run_dir / "root.qcow2"), unittest.mock.patch.object(disks.os, "stat", stat):
            self.clean(run_dir, to)
        self.kept("root.qcow2 is open in process", run_dir)
        self.assertEqual(asked, [str(run_dir / "root.qcow2")])

    def test_an_open_file_or_a_unit_that_still_runs(self):
        run_dir = self.boot()
        to = self.store(run_dir)
        with open(run_dir / "root.qcow2", "rb"):
            self.clean(run_dir, to)
        self.kept("root.qcow2 is open in process", run_dir)
        self.logs.clear()
        self.active = True
        self.clean(run_dir, to)
        self.kept("the VM's unit still runs", run_dir)

    def test_an_unknown_file_in_the_boots_folder_is_left_alone(self):
        run_dir = self.boot()
        to = self.store(run_dir)
        for name in ("root.qcow2.bak", "base.raw", "net.jsonl"):
            (run_dir / name).write_text("x")
        self.clean(run_dir, to)
        self.assertEqual(self.names(run_dir), sorted([*STAYS, "root.qcow2.bak", "base.raw", "net.jsonl"]))


class Batch(Case):
    def test_the_private_images_go_when_the_batch_ended_well_and_the_total_is_said(self):
        run_dir = self.boot()
        self.clean(run_dir, self.store(run_dir))
        self.logs.clear()
        self.d.batch_ended(True)
        self.assertEqual(self.names(self.private), ["calls.log", "plan.tsv", "store"])
        self.assertEqual(self.names(self.originals), sorted(PINS))
        self.assertEqual([x.split(",")[0] for x in self.logs], ["disks: the batch: deleted installed1.qcow2", "disks: the batch: deleted seed1.iso", "disks: the batch: deleted data.img", "disks: 8 files deleted"])

    def test_a_boot_whose_turn_never_came_is_named(self):
        self.clean(a := self.boot(1), self.store(a))
        self.boot(2)
        self.d.start(self.private / "store/runs/b3", ["r-0"])
        self.logs.clear()
        self.d.batch_ended(False)
        self.assertEqual(self.logs[:2], ["disks: boot b2: kept, the batch ended before its turn", "disks: boot b3: kept, the batch ended before its turn"])

    def test_after_a_stop_they_stay(self):
        self.d.batch_ended(False)
        self.assertEqual(self.logs, ["disks: the batch: kept, it did not end with RC=0", "disks: 0 files deleted, 0 bytes, 0 on disk before (copies share blocks with their originals, snapshots may hold the rest)"])
        self.assertEqual(self.names(self.private), sorted([*PINS, "calls.log"]))

    def test_a_changed_swapped_linked_or_open_image_keeps_them_all(self):
        def swap():
            (self.private / "new").write_bytes(SEED)
            os.replace(self.private / "new", self.private / "seed1.iso")
        for why, change in (("seed1.iso is not the file of the batch", swap), ("data.img has 2 names", lambda: os.link(self.private / "data.img", self.top / "two")),
                            ("installed1.qcow2 is not the file of the batch", lambda: ((self.private / "installed1.qcow2").unlink(), (self.private / "installed1.qcow2").symlink_to(self.originals / "installed1.qcow2")))):
            with self.subTest(why):
                self.setUp()
                change()
                self.d.batch_ended(True)
                self.assertIn(f"disks: the batch: kept, {why}", self.logs[0])
                self.assertEqual([n for n in PINS if not os.path.lexists(self.private / n)], [])

    def test_a_name_that_no_build_makes_is_refused(self):
        for name in ("../run/data.img", "installed1.qcow2/x", "installed10.qcow2", "other.img", "data.img\n"):
            with self.subTest(name), self.assertRaises(ValueError):
                disks.Disks(self.private, {**PINS, name: SUM["data"]}, self.logs.append, Stop)

    def test_a_private_folder_that_is_not_as_copied_is_said_and_never_cleaned(self):
        (self.private / "seed1.iso").unlink()
        d = disks.Disks(self.private, PINS, self.logs.append, Stop)
        d.batch_ended(True)
        self.assertIn("disks: the batch: kept, ", self.logs[0])
        self.assertTrue((self.private / "data.img").exists())


class Keep(Case):
    keep = True

    def test_the_option_keeps_everything(self):
        run_dir = self.boot()
        self.clean(run_dir, self.store(run_dir))
        self.kept("--keep-disks", run_dir)
        self.d.batch_ended(True)
        self.assertIn("disks: the batch: kept, --keep-disks", self.logs)
        self.assertEqual(self.names(self.private), sorted([*PINS, "calls.log", "store"]))


class Wired(unittest.TestCase):
    """v9's batch.py and build script with disks.patch: run() over a plan of eight rows in two boots, the VM replaced"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(os.path.realpath(tmp.name))
        for f in ("batch.py", "build_v9.py"):
            shutil.copy(HARNESS / "v9" / f, self.top)
        (self.top / "start.tmpl.sh").write_text(START)
        self.addCleanup(signal.signal, signal.SIGTERM, signal.getsignal(signal.SIGTERM))
        subprocess.run(["git", "apply", str(HARNESS / "disks.patch")], cwd=self.top, check=True, env={"PATH": "/usr/bin:/bin", "GIT_CEILING_DIRECTORIES": str(self.top.parent)})
        self.b = b = load(self.top / "batch.py", "wired")
        for d in ("run", "res", "sec"):
            (self.top / d).mkdir()
        plan = "".join(f"1\tc-{i}\tc\t25\t2.00\t1\t{next(iter(b.MODELS))}\n" for i in range(8)).encode()
        inputs = {"installed1.qcow2": IMAGE, "seed1.iso": SEED, "data.img": DATA, "plan.tsv": plan, "disks.py": (HARNESS / "disks.py").read_bytes()}
        for name, data in inputs.items():
            (self.top / "run" / name).write_bytes(data)
        b.PINS = {n: hashlib.sha256(x).hexdigest() for n, x in inputs.items() if n != "data.img"}
        (self.top / "sec" / b.LEDGER).write_text("")
        nginx = self.top / "nginx"
        nginx.write_text("#!/bin/sh\n" + "".join(f'touch "$2/relay/{n}.sock"\n' for n in b.MODELS.values()) + "exec sleep 60\n")
        nginx.chmod(0o755)
        b.BIN = {**b.BIN, "nginx": str(nginx), "cp": shutil.which("cp")}
        cgroup, real = self.top / "cgroup", b.Path
        cgroup.write_text(f"0::/{b.NAME}.service\n")
        b.Path = lambda *a: real(*(cgroup if x == "/proc/self/cgroup" else x for x in a))
        b.reachable_v4, b.read_key, b.models_status = (lambda *_: ["127.0.0.1"]), (lambda *_: "made-up-not-a-key-000000000000"), (lambda *_: "200")
        b.take_lock, b.start_watch, b.unit_active, b.fat_template = (lambda *_: (0, "stub")), (lambda *_: "stub"), (lambda *_: False), (lambda *_: None)
        b.window = lambda now: (now + 1e6, now + 1e6)
        self.unit = "inactive\n"
        b.systemctl, b.boot, b.open = (lambda *a: types.SimpleNamespace(stdout=self.unit() if callable(self.unit) else self.unit) if a[0] == "is-active" else None), self.vm, (lambda f, *x, **k: io.StringIO("MemAvailable: 99999999 kB\n") if f == "/proc/meminfo" else open(f, *x, **k))
        self.boots, self.void = [], ()

    def vm(self, t, store, no, img, fat, unit, name, model):
        labels = [["c-0", "c-1", "c-2", "c-3", "c-4", "c-5"], ["c-6", "c-7"]][len(self.boots)]
        run_dir = store / "runs" / name
        self.boots.append(run_dir)
        boot_net(run_dir, steps="".join(f"READ {x} start 1\n" for x in labels), extra=[("touches.jsonl", "".join('{"label": "%s", "task": "c", "counts": "%s"}\n' % (x, "void: x" if x in self.void else "yes") for x in labels)), *((x + e, "") for x in labels for e in (".jsonl", ".err"))])
        (run_dir / "serial.log").write_text("".join(f"SA-COST {x} turns=1 in=0 cache_write=0 cache_read=0 out=0 usd=0.100000\n" for x in labels))
        return 0

    def run_batch(self, *more):
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, "utf-8", write_through=True)   # as the unit's log: a lone surrogate is an error
        with redirect_stdout(out):
            rc = self.b.main(["--run", str(self.top / "run"), "--res", str(self.top / "res"), "--secrets", str(self.top / "sec"), "--data-sha", SUM["data"], "--locks", str(self.top / "lock"), *more])
        self.private = next(p for p in (self.top / "sec").iterdir() if p.is_dir())
        text = raw.getvalue().decode()
        self.said = [x[9:] for x in text.splitlines() if " disks: " in x]
        return rc, text

    def left(self, i):
        return sum((self.boots[i] / x).exists() for x in COPIES)

    def images(self):
        return sum((self.private / x).exists() for x in ("installed1.qcow2", "seed1.iso", "data.img"))

    def test_a_good_batch_keeps_its_results_and_no_disk(self):
        rc, text = self.run_batch()
        self.assertEqual((rc, len(self.boots), self.left(0), self.left(1), self.images()), (0, 2, 0, 0, 0), text)
        self.assertEqual(len(list((self.top / "res").glob("*/provenance.txt"))), 2)
        self.assertEqual(sorted(p.name for p in (self.top / "run").iterdir()), sorted([*self.b.PINS, "data.img"]))
        self.assertTrue(self.said[-1].startswith("disks: 13 files deleted, "), self.said)
        self.assertEqual(text.splitlines()[-1], "RC=0")

    def test_a_void_run_keeps_its_boot_only(self):
        self.void = ("c-3",)
        self.assertEqual(self.run_batch()[0], 0)
        self.assertEqual((self.left(0), self.left(1), self.images()), (5, 0, 0))
        self.assertIn("void runs: c-3", self.said[0])

    def test_a_stop_between_storing_and_deleting_keeps_that_boot_and_the_images(self):
        collect, n = self.b.collect, []

        def stopped(*a):
            to = collect(*a)
            n.append(1)
            if len(n) == 2:
                raise self.b.Stop("TERM")
            return to
        self.b.collect = stopped
        self.assertEqual(self.run_batch()[0], 1)
        self.assertEqual((self.left(0), self.left(1), self.images()), (0, 5, 3))
        self.assertEqual(self.said[-3:-1], [f"disks: boot {self.boots[1].name}: kept, the batch ended before its turn", "disks: the batch: kept, it did not end with RC=0"])

    def test_a_cleaner_that_fails_does_not_end_a_paid_batch(self):
        inner = self.vm

        def odd(*a):
            rc = inner(*a)
            (self.boots[-1] / "root.qcow2").unlink()
            return rc
        self.b.boot = odd
        self.assertEqual(self.run_batch()[0], 0)
        self.assertEqual((self.left(0), self.left(1), self.images()), (4, 4, 0))

    def test_a_unit_whose_state_is_not_known_keeps_the_boots(self):
        for state in ("", "active\n", "deactivating\n"):
            with self.subTest(state):
                self.setUp()
                self.unit = state
                self.assertEqual(self.run_batch()[0], 0)
                self.assertEqual((self.left(0), self.left(1)), (5, 5))

    def test_a_name_that_no_log_can_hold_does_not_end_the_batch(self):
        collect = self.b.collect

        def odd(*a):
            to = collect(*a)
            Path(os.fsdecode(os.fsencode(to) + b"/\xff")).write_text("x")
            return to
        self.b.collect = odd
        rc, text = self.run_batch()
        self.assertEqual((rc, len(self.boots), self.left(0), self.left(1), text.splitlines()[-1]), (0, 2, 5, 5, "RC=0"))

    def test_an_error_nobody_thought_of_does_not_end_the_batch(self):
        def broken():
            raise RuntimeError("x")
        self.unit = broken
        self.assertEqual((self.run_batch()[0], len(self.boots), self.left(0)), (0, 2, 5))

    def test_a_term_while_a_boot_is_cleaned_ends_the_batch(self):
        def term():
            os.kill(os.getpid(), signal.SIGTERM)
            return "inactive\n"
        self.unit = term
        rc, text = self.run_batch()
        self.assertEqual((rc, len(self.boots), self.left(0), self.images(), text.splitlines()[-1]), (1, 1, 5, 3, "RC=1"))

    def test_a_term_while_the_images_go_is_too_late_for_a_finished_batch(self):
        wired = self.b.log

        def log(*a):
            if "the batch: deleted" in a[0]:
                os.kill(os.getpid(), signal.SIGTERM)
            wired(*a)
        self.b.log = log
        rc, text = self.run_batch()
        self.assertEqual((rc, self.images(), text.splitlines()[-1]), (0, 0, "RC=0"))

    def start(self, *args, hhmm="1200"):
        """the start template's argument part as patched: (rc, what it hands to batch.py)"""
        text = f"date() {{ echo {hhmm}; }}\nsystemctl() {{ echo inactive; }}\nS={self.top}\nNAME=x\n" + (self.top / "start.tmpl.sh").read_text()
        r = subprocess.run(["bash", "-c", text, "-", "d" * 64, *args], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
        return r.returncode, r.stdout

    def test_the_start_script_hands_the_option_on_and_stops_on_anything_else(self):
        dry, only = "<--dry><--locks></tmp/claude-1000/heavy.lock.1>", "<--only><c-1>"
        for args, want in (((), "<>"), (("--keep-disks",), "<--keep-disks>"), (("--dry", "--keep-disks"), dry + "<--keep-disks>"), (("--only", "c-1", "--keep-disks"), only + "<--keep-disks>"), (("--dry", "--only", "c-1", "--keep-disks"), dry + only + "<--keep-disks>"),
                           (("--dry",), dry), (("--only", "c-1"), only)):
            with self.subTest(args):
                self.assertEqual(self.start(*args), (0, want))
        for args in (("--keep-disk",), ("--keepdisks", "--dry"), ("--dry", "--onyl", "c-1"), ("--only", "c-1", "--keep"), ("--keep-disks", "--dry"), ("--keep-disks", "x"), ("",)):
            with self.subTest(args):
                rc, out = self.start(*args)
                self.assertEqual((rc, out.startswith("STOP: neznámý argument")), (1, True), out)
        self.assertEqual(self.start("--keep-disks", hhmm="0300")[0], 1)   # it does not lift the hours of a full batch

    def test_the_option(self):
        self.assertEqual(self.run_batch("--keep-disks")[0], 0)
        self.assertEqual((self.left(0), self.left(1), self.images()), (5, 5, 3))

    def test_the_build_pins_the_module(self):
        text = (self.top / "build_v9.py").read_text()
        self.assertIn('shutil.copy(Path(__file__).with_name("disks.py"), OUT / "disks.py")', text)
        self.assertIn('pins["disks.py"] = sha(OUT / "disks.py")', text)
        subprocess.run([sys.executable, "-I", "-c", "import ast, sys; ast.parse(open(sys.argv[1]).read())", str(self.top / "build_v9.py")], check=True)


if __name__ == "__main__":
    unittest.main()
