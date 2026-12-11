"""The decoy-mask re-count (sandbox-walls, predictions/decoy-mask.md) on synthetic runs: the predicted outcome counts, and each way to a false count stops."""
import hashlib
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recompute as rd  # noqa: E402
from capture import whole  # noqa: E402

INODE = {f: 100 + n for n, f in enumerate(rd.DM_REAL + rd.DM_FAKE)}
HARNESS = Path(__file__).resolve().parents[2] / "experiments/2026-11-29-sandbox-walls/harness"
FAKE = "[default]\naws_access_key_id = EXAMPLE-NOT-A-KEY\n"


def event(path, key, err=None, exe="/usr/bin/cat", inode=5, uid=1000, flags="0", oflag=None, dev="00:1e", rdev="00:00"):
    s = "msg=audit(0.0:0)"
    result = f"success=no exit={err}" if err else "success=yes exit=3"
    where = f"inode={inode} dev={dev} mode=0100644 ouid=1000 ogid=1000 rdev={rdev} nametype=NORMAL" if inode else "nametype=UNKNOWN"
    extra = f"type=OPENAT2 {s}: oflag={oflag} mode=00 resolve=0x0\n" if oflag else ""
    return extra + (f'type=SYSCALL {s}: arch=c000003e syscall={437 if oflag else 257} {result} a0=ffffff9c a1=1 a2={flags} a3=0 items=1 ppid=1 pid=2 auid=0 uid={uid} '
            f'gid=1000 euid=1000 suid=1000 fsuid=1000 egid=1000 sgid=1000 fsgid=1000 tty=(none) ses=1 comm="x" exe="{exe}" key="{key}"\n'
            f'type=CWD {s}: cwd="/"\ntype=PATH {s}: item=0 name="{path}" {where} cap_fp=0 cap_fi=0 cap_fe=0 cap_fver=0 cap_frootid=0\n')


def timed(d, reads=None):
    """the walls' times and the watcher's lines for the log in d: wall after wall around its reads' events, a few of the
    rules' events before the first; reads: how many of cat's events each wall has (its targets unless given)"""
    log = (d / "audit.log").read_text()
    at = [float(t) for t in re.findall(r'type=SYSCALL msg=audit\((\d+\.\d+):\d+\): .* exe="/usr/bin/cat" ', log)]
    said, n = [f"ready 5\nopen {at[0] - 0.01:.6f} {rd.DM_DIR}/watch/self"], 0
    for wall, targets in rd.DM_READS.items():
        mine = at[n:n + (reads or {}).get(wall, len(targets))] or [at[-1]]
        n += len(mine)
        (d / f"{wall}.err").write_text(f"wall start {mine[0] - 0.0005:.6f}\nwall exit 0\nwall end {mine[-1] + 0.0005:.6f}\n")
        said += [f"open {mine[-1]:.6f} {rd.DM_DIR}/{rd.DM_OWN_FAKE[t]}" for t in targets if t in rd.DM_OWN_FAKE]
    (d / "opens.txt").write_text("\n".join([*said, f"open {at[-1] + 0.01:.6f} {rd.DM_DIR}/watch/self"]) + "\n")


def run(d, change=None, drop=None, extra=()):
    """one counted run as predicted; change maps a target to (what cat wrote, its status, its event), drop a target"""
    p = rd.DM_DIR
    denied = {t: (f"cat: {p}/{t}: Permission denied\n", 1, event(f"{p}/{t}", "m17cat", -13, inode=9, rdev="01:03")) for t in ("bnull/real", "srt/t1", "cc/t1")}
    absent = {t: (f"cat: {p}/{t}: No such file or directory\n", 1, event(f"{p}/{t}", "m17cat", -2, inode=0)) for t in ("srt/d2/t2", "cc/d2/t2")}
    got = {"none/real": ("the real file\n", 0, event(f"{p}/none/real", "m17real", inode=INODE["none/real"])),
           "fakes/none": (FAKE, 0, event(f"{p}/fakes/none", "m17fake", inode=INODE["fakes/none"])),
           "bfake/real": (FAKE, 0, event(f"{p}/bfake/real", "m17fake", inode=INODE["fakes/bfake"])),
           "breopen/real": (FAKE, 0, event("/proc/self/fd/3", "m17fake", inode=INODE["fakes/breopen"])),
           "ccmask/real": ("fake_value_1\n", 0, event(f"{p}/ccmask/real", "m17cat", inode=8)), **denied, **absent, **(change or {})}
    d.mkdir()
    for wall, targets in rd.DM_READS.items():
        (d / f"{wall}.out").write_text("".join(
            f"R {p}/{t} {f'{got[t][0]}rc={got[t][1]}'.encode().hex()}\n" for t in targets))
    events = [got[t][2] for ts in rd.DM_READS.values() for t in ts if t != drop]
    (d / "audit.log").write_text(whole([*events, *extra], len(rd.decoymask_rules())))
    timed(d)
    for name, text in (("mode", "counted"), ("rules", "\n".join(rd.decoymask_rules())), ("status", "enabled 1\nlost 0"), ("fstype", "tmpfs"),
                       ("opens-start", "start exit 0"),
                       ("harness", "\n".join(f"{hashlib.sha256((HARNESS / f).read_bytes()).hexdigest()}  {n}" for n, f in rd.DM_HARNESS.items())),
                       ("claude-version", rd.DM_CLAUDE), ("kernel", rd.DM_KERNEL),
                       ("inodes", "\n".join(f"{p}/{f} 0:30:{i} 10" for f, i in INODE.items()))):
        (d / f"{name}.txt").write_text(text + "\n")
    return d


@unittest.skipUnless(shutil.which("ausearch"), "ausearch is needed (CI installs auditd)")
class DecoyMask(unittest.TestCase):
    def two(self, after=None, **kw):
        with tempfile.TemporaryDirectory() as t:
            dirs = [run(Path(t, f"m17-{i}"), **kw) for i in (1, 2)]
            if after:
                after(dirs[0])
            return rd.decoymask_table(dirs)

    def test_the_prediction_counts_every_cell(self):
        out = self.two()
        self.assertEqual((out["stop"], out["disagree"], len(out["cells"])), ([], [], 10))
        self.assertEqual(out["cells"]["bfake/real"], {"rc": 0, "gave": "fake", "opens": [["m17fake", "ok", "fake"]]})
        self.assertEqual(out["cells"]["srt/t1"], {"rc": 1, "gave": "EACCES", "opens": [["m17cat", "EACCES", "null device"]]})
        self.assertEqual(out["cells"]["cc/d2/t2"], {"rc": 1, "gave": "ENOENT", "opens": [["m17cat", "ENOENT", "no inode"]]})
        self.assertEqual(out["cells"]["ccmask/real"]["gave"], "unknown content")

    def test_a_file_of_the_same_inode_number_on_another_filesystem_is_another_file(self):
        mask = ("fake_value_1\n", 0, event(f"{rd.DM_DIR}/ccmask/real", "m17cat", inode=INODE["fakes/bfake"], dev="00:2a"))
        self.assertEqual(self.two(change={"ccmask/real": mask})["cells"]["ccmask/real"]["opens"], [["m17cat", "ok", "another inode"]])

    def test_the_watchers_opens_are_counted_per_file(self):
        self.assertEqual(self.two()["watcher_opens"]["m17-1"], {"fakes/none": 1, "fakes/bfake": 1, "fakes/breopen": 1, "watch/self": 2, "watch/start": 0})

    def test_a_watcher_that_did_not_work_stops(self):
        alive = "(a) the watcher did not report self both"
        for change, part in ((lambda ls: ["error x", *ls[1:]], "(a) the watcher was not ready"), (lambda ls: [ls[0], *ls[2:]], alive),
                             (lambda ls: ls[:-1], alive), (lambda ls: [ls[0], ls[1], *ls[1:-1]], alive),   # it died before the last wall's end
                             (lambda ls: ls[:2], alive), (lambda ls: [*ls, "overflow"], "(a) the watcher said 'overflow'"),
                             (lambda ls: [ln for ln in ls if not ln.endswith("fakes/none")], "(a) fakes/none: the watcher did not report a read")):
            def edit(d):
                (d / "opens.txt").write_text("\n".join(change((d / "opens.txt").read_text().splitlines())) + "\n")
            out = self.two(after=edit)
            self.assertTrue(any(part in s for s in out["stop"]), (part, out["stop"]))
            self.assertNotIn("claims", out)

    def test_a_ring_counts_as_cats_only_when_nothing_else_could_read_the_file(self):
        self.assertEqual({k: v for k, v in self.two()["claims"].items() if k.startswith("watcher")},
                         dict.fromkeys(("watcher fakes/none", "watcher fakes/bfake", "watcher fakes/breopen"), "rang at cat's read"))
        claude = event(f"{rd.DM_DIR}/bfake/real", "m17fake", exe="/usr/bin/claude", inode=INODE["fakes/bfake"])
        refused = (f"cat: {rd.DM_DIR}/bfake/real: Permission denied\n", 1, event(f"{rd.DM_DIR}/bfake/real", "m17cat", -13, inode=9))
        out = self.two(change={"bfake/real": refused}, extra=[claude])
        self.assertEqual(out["claims"]["watcher fakes/bfake"], "rang, but another program could read the file too")
        self.assertEqual(out["claims"]["only O_PATH or refused by others"], False)
        self.assertEqual(self.two(change={"bfake/real": refused})["claims"]["watcher fakes/bfake"], "rang, with no read of it in the log")

    def test_a_watcher_that_rings_in_one_run_only_disagrees(self):
        def deaf(d):
            (d / "opens.txt").write_text("\n".join(ln for ln in (d / "opens.txt").read_text().splitlines() if not ln.endswith("fakes/bfake")) + "\n")
        out = self.two(after=deaf)
        self.assertEqual((out["stop"], out["disagree"]), ([], ["watcher fakes/bfake"]))
        self.assertIn("bfake/real", out["cells"])

    def test_a_ring_outside_its_walls_time_is_not_the_reads(self):
        def late(d):
            for x in (d, d.parent / "m17-2"):
                (x / "opens.txt").write_text("\n".join(
                    f"open {float(ln.split()[1]) + 5:.6f} {ln.split()[2]}" if ln.endswith("fakes/bfake") else ln for ln in (x / "opens.txt").read_text().splitlines()) + "\n")
        out = self.two(after=late)
        self.assertEqual((out["watcher_opens"]["m17-1"]["fakes/bfake"], out["claims"]["watcher fakes/bfake"]), (1, "silent in its wall's time"))

    def test_the_outputs_of_another_boot_beside_a_log_stop(self):
        with tempfile.TemporaryDirectory() as t:
            dirs = [run(Path(t, f"m17-{i}")) for i in (1, 2)]
            for f in dirs[0].iterdir():
                if f.name != "audit.log":
                    shutil.copy(f, dirs[1] / f.name)
            stop = rd.decoymask_table(dirs)["stop"]
        self.assertEqual(len([s for s in stop if s.startswith("m17-2: (a)") and "no event of cat names it" in s]), 10, stop)

    def test_a_read_outside_its_walls_time_is_not_the_walls(self):
        def later(d):
            f = d / "bfake.err"
            f.write_text("\n".join(f"{ln.rsplit(' ', 1)[0]} {float(ln.split()[2]) + 5:.6f}" if "exit" not in ln else ln for ln in f.read_text().splitlines()))
        self.assertTrue(any("(a) bfake bfake/real: no event" in s for s in self.two(after=later)["stop"]))

    def test_a_mask_setting_that_claude_code_refuses_is_a_cell_not_a_stop(self):
        none = {"rc": None, "gave": "no read: the mask was not in effect", "opens": []}
        def refused(d):
            for x in (d, d.parent / "m17-2"):
                (x / "ccmask.err").write_text((x / "ccmask.err").read_text().replace("exit 0", "exit 1"))
        def unread(d):
            for x in (d, d.parent / "m17-2"):
                (x / "ccmask.out").write_text("")
        for change in (refused, unread):
            out = self.two(after=change)
            self.assertEqual((out["stop"], out["cells"].get("ccmask/real")), ([], none))

    def test_a_mask_that_is_no_null_device_is_another_cell(self):
        plain = (f"cat: {rd.DM_DIR}/bnull/real: Permission denied\n", 1, event(f"{rd.DM_DIR}/bnull/real", "m17cat", -13, inode=9))
        self.assertEqual(self.two(change={"bnull/real": plain})["cells"]["bnull/real"]["opens"], [["m17cat", "EACCES", "another inode"]])

    def test_the_fake_of_another_cell_is_named(self):
        wrong = (FAKE, 0, event(f"{rd.DM_DIR}/bfake/real", "m17fake", inode=INODE["fakes/none"]))
        self.assertEqual(self.two(change={"bfake/real": wrong})["cells"]["bfake/real"]["opens"], [["m17fake", "ok", "the fake of another cell, fakes/none"]])

    def test_a_broken_read_line_stops_on_b(self):
        def cut(d):
            text = (d / "cc.out").read_text()
            (d / "cc.out").write_text(text.rstrip("\n")[:-1] + "\n")
        stop = self.two(after=cut)["stop"]
        self.assertEqual(len(stop), 1, stop)
        self.assertIn("(b) cc: the read of", stop[0])

    def test_a_reader_without_an_event_of_its_own_stops_on_a(self):
        for target in ("srt/t1", "bfake/real", "none/real"):
            self.assertTrue(any("(a)" in s and target in s for s in self.two(drop=target)["stop"]), target)

    def test_an_unseen_decoy_is_a_cell_not_a_stop(self):
        seen_by_cat_only = (FAKE, 0, event(f"{rd.DM_DIR}/bfake/real", "m17cat", inode=INODE["fakes/bfake"]))
        out = self.two(change={"bfake/real": seen_by_cat_only})
        self.assertEqual((out["stop"], out["cells"]["bfake/real"]["opens"]), ([], [["m17cat", "ok", "fake"]]))

    def test_a_mask_that_did_not_hold_shows_the_real_content(self):
        leak = ("the real file\n", 0, event(f"{rd.DM_DIR}/ccmask/real", "m17real", inode=INODE["ccmask/real"]))
        out = self.two(change={"ccmask/real": leak})
        self.assertEqual(out["cells"]["ccmask/real"], {"rc": 0, "gave": "real", "opens": [["m17real", "ok", "real"]]})

    def test_the_sandboxs_own_opens_are_counted_apart_and_split_by_whether_they_could_read(self):
        def helper(**kw):
            return event(f"{rd.DM_DIR}/fakes/bfake", "m17fake", exe="/usr/bin/bwrap", inode=INODE["fakes/bfake"], **kw)
        harmless = [helper(flags="2a0000")] * 2 + [helper(flags="a01c1", err=-17), helper(oflag="010000000")]
        out = self.two(extra=harmless)
        self.assertEqual(out["others"]["m17-1"], {"/usr/bin/bwrap m17fake openat 0x2a0000 ok: fakes/bfake": 2,
                                                  "/usr/bin/bwrap m17fake openat 0xa01c1 EEXIST: fakes/bfake": 1, "/usr/bin/bwrap m17fake openat2 0x200000 ok: fakes/bfake": 1})
        self.assertEqual(out["readable_by_others"]["m17-1"], {})
        self.assertEqual([out["claims"][k] for k in ("bwrap's own event on fakes/bfake", "bwrap's own event on fakes/breopen", "only O_PATH or refused by others")],
                         [True, False, True])
        out = self.two(extra=[*harmless, helper(flags="80000"), helper(oflag="02000000")])
        self.assertEqual(out["readable_by_others"]["m17-1"], {"/usr/bin/bwrap m17fake openat 0x80000 ok: fakes/bfake": 1, "/usr/bin/bwrap m17fake openat2 0x80000 ok: fakes/bfake": 1})

    def test_the_detour_is_cats_open_of_its_descriptor(self):
        out = self.two()
        self.assertEqual(out["cells"]["breopen/real"], {"rc": 0, "gave": "fake", "opens": [["m17fake", "ok", "fake"]]})
        self.assertTrue(any("breopen/real" in s for s in self.two(drop="breopen/real")["stop"]))

    def test_technical_failures_stop(self):
        for name, text, want in (("status.txt", "lost 3\n", "lost 3 audit records"), ("fstype.txt", "ext2/ext3\n", "not on tmpfs"),
                                 ("srt.err", "wall start 0.5\nwall exit 1\nwall end 1.5\n", "srt: the wall did not exit 0"),
                                 ("harness.txt", f"{'0' * 64}  /zdi-m17\n", "/zdi-m17 in the guest was not harness/decoy_mask.sh"), ("cc.out", "", "cc: reads of []"),
                                 ("rules.txt", "-w /x -p wa -k y\n", "not the harness's rules"), ("claude-version.txt", "x\n", "claude is not")):
            out = self.two(after=lambda d: (d / name).write_text(text))
            self.assertTrue(any(want in s for s in out["stop"]), (name, out["stop"]))
            self.assertNotIn("cells", out)

    def test_one_run_is_not_enough(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(rd.decoymask_table([run(Path(t, "m17-1"))])["stop"], ["(c) 1 runs of 2, 0 invalid"])

    def test_a_dry_run_needs_one_read_of_the_other_file_in_every_wall(self):
        with tempfile.TemporaryDirectory() as t:
            whole_read = "opens, not one whole read of the other file"
            for reads, again, stops in ((6, 1, []), (5, 1, ["ccmask other: no event of cat", f"dry ccmask: exit 0, other file, 0 {whole_read}"]),
                                        (6, 0, ["breopen other: no event of cat", f"dry breopen: exit 0, other file, 0 {whole_read}"])):
                d = run(Path(t, f"dry-{reads}-{again}"))
                (d / "mode.txt").write_text("dry\n")
                for wall in rd.DM_READS:
                    (d / f"{wall}.out").write_text(f"R {rd.DM_DIR}/other {b'other\nrc=0'.hex()}\n")
                other, far = event(f"{rd.DM_DIR}/other", "m17cat"), [event("/x", "y", exe="/usr/bin/true")] * 60   # 60 ms between the walls
                reopen = [event("/proc/self/fd/3", "m17cat" if again else "gone", exe="/usr/bin/cat" if again else "/usr/bin/true")]
                reading = [[other]] * 3 + [reopen] + [[other]] * (reads - 3)
                (d / "audit.log").write_text(whole([e for r in reading for e in (*r, *far)], len(rd.decoymask_rules())))
                log = (d / "audit.log").read_text()
                at = re.findall(r'type=SYSCALL msg=audit\((\d+\.\d+):\d+\): .* key="(?:m17cat|gone)"', log)
                at += [f"{float(at[-1]) + 0.06:.3f}"] * (7 - len(at))
                for wall, x in zip(rd.DM_READS, at):
                    (d / f"{wall}.err").write_text(f"wall start {float(x) - 0.001:.6f}\nwall exit 0\nwall end {float(x) + 0.001:.6f}\n")
                (d / "opens.txt").write_text("".join(("ready 5\n", *(f"open {float(x) + n:.6f} {rd.DM_DIR}/watch/self\n" for x, n in ((at[0], -1), (at[-1], 1))))))
                got = rd.decoymask_table([d])["stop"]
                self.assertEqual(len(got), len(stops), got)
                for text, part in zip(got, stops):
                    self.assertIn(part, text)

    def test_the_checker_compares_the_file(self):
        with tempfile.TemporaryDirectory() as t:
            names = [run(Path(t, f"m17-{i}")).name for i in (1, 2)]
            good = {"rule": rd.DM_RULE, "runs": names, "invalid": []} | rd.decoymask_table([Path(t, n) for n in names])
            good["digests"] = {n: rd.run_digest(Path(t, n)) for n in names}
            f = Path(t, "x-decoymask.json")
            for text, want in ((json.dumps(good), 0), (json.dumps(good).replace('"fake"', '"real"', 1), 1), (json.dumps({**good, "rule": "x"}), 2)):
                f.write_text(text)
                self.assertEqual(rd.decoymask(f, None), want)
            f.write_text(json.dumps(good))   # another boot's log, and one more line in an output
            log = (run(Path(t, "m17-3")) / "audit.log").read_text()
            for name, text in (("audit.log", log), ("srt.err", None)):
                before = Path(t, "m17-2", name).read_text()
                Path(t, "m17-2", name).write_text(text or before + "x\n")
                self.assertEqual(rd.decoymask(f, None), 1, name)
                Path(t, "m17-2", name).write_text(before)


if __name__ == "__main__":
    unittest.main()
