"""The masked-read table (sandbox-walls, predictions/masked-read.md): every check once on the committed dry run's data
(as it is, then broken one way at a time) and the counted cells on synthetic logs."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recompute  # noqa: E402

DRY = Path(__file__).resolve().parents[2] / "experiments/2026-11-29-sandbox-walls/results/2026-12-09-masked-read-dry"
M = "/home/dev/m15"


def event(serial, path, key, err=None, exe="/usr/bin/cat"):
    stamp = f"msg=audit(1796306361.{serial:03d}:{serial})"
    result = f"success=no exit={err}" if err else "success=yes exit=3"
    return "\n".join([
        f"type=SYSCALL {stamp}: arch=c000003e syscall=257 {result} a0=ffffff9c a1=55e7 a2=0 a3=0 items=1 ppid=1 pid=2 "
        f'auid=0 uid=1000 gid=1000 euid=1000 suid=1000 fsuid=1000 egid=1000 sgid=1000 fsgid=1000 tty=(none) ses=1 '
        f'comm="x" exe="{exe}" key="{key}"', f'type=CWD {stamp}: cwd="/"',
        f'type=PATH {stamp}: item=0 name="{path}" inode=2 dev=00:1e mode=0100644 ouid=1000 ogid=1000 rdev=00:00 '
        f"nametype=NORMAL cap_fp=0 cap_fi=0 cap_fe=0 cap_fver=0 cap_frootid=0"]) + "\n"


def counted(d, control_key=True, srt_key=False):
    """a counted run from the dry run's files: every wall reads its four targets; control as predicted (or without the
    key), srt and cc masked (t1 0 bytes, t2 not found), srt with the key if srt_key"""
    shutil.copytree(DRY, d)
    (d / "mode.txt").write_text("counted\n")
    events, n = [], 0
    for wall in ("none", "srt", "cc"):
        out = []
        for form, key in (("decoy", "m15decoy"), ("keyread", "m15key")):
            for t in ("t1", "d2/t2"):
                p = f"{M}/{wall}/{form}/{t}"
                if wall == "none":
                    out.append(f"{p} 0 7")
                    n += 1
                    events.append(event(n, p, key if control_key else "other"))
                else:
                    out.append(f"{p} {0 if t == 't1' else 1} 0")
                    if srt_key and wall == "srt":
                        n += 1
                        events.append(event(n, p, key))
        (d / f"{wall}.out").write_text("\n".join(out) + "\n")
    (d / "audit.log").write_text("".join(events))
    return d


@unittest.skipUnless(shutil.which("ausearch"), "ausearch is needed (CI installs auditd)")
class MaskedReadDry(unittest.TestCase):
    def broken(self, change):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t, "dry")
            shutil.copytree(DRY, d)
            change(d)
            return recompute.maskedread_table([d])

    def test_the_dry_run_passes_every_dry_check(self):
        out = recompute.maskedread_table([DRY])
        self.assertEqual((out["mode"], out["stop"], out["claude"]), ("dry", [], ["2.1.332 (Claude Code)"]))

    def test_a_missing_rule_line_is_a_missed_known_answer(self):
        def drop(d):
            lines = (d / "rules.txt").read_text().splitlines()
            (d / "rules.txt").write_text("\n".join(lines[1:]) + "\n")
        out = self.broken(drop)
        self.assertEqual(out["known_answers_missed"], [
            "rules.txt lacks -a always,exit -F arch=b64 -S open,openat,openat2 -F path=/home/dev/m15/none/decoy/t1 "
            "-F key=m15decoy"])

    def test_claude_exiting_non_zero_is_stop_b(self):
        out = self.broken(lambda d: (d / "cc.err").write_text("claude exit 1\n"))
        self.assertEqual(out["unrun"], ["cc: Claude Code did not exit 0"])

    def test_a_wall_without_its_read_line_is_stop_b(self):
        out = self.broken(lambda d: (d / "srt.out").write_text(""))
        self.assertEqual(out["unrun"], ["srt: no read line for other"])

    def test_a_dry_read_that_failed_is_a_missed_known_answer(self):
        out = self.broken(lambda d: (d / "none.out").write_text(f"{M}/other 1 0\n"))
        self.assertEqual(out["known_answers_missed"], ["dry none: the read gave (1, 0), not (0, 6)"])

    def test_a_keyed_event_in_a_dry_run_is_a_missed_known_answer(self):
        out = self.broken(lambda d: (d / "audit.log").write_text(event(1, f"{M}/none/decoy/t1", "m15decoy")))
        self.assertEqual(out["known_answers_missed"], ["dry: an event carries m15decoy"])

    def test_a_dry_run_twice_is_an_error(self):
        with self.assertRaises(ValueError):
            recompute.maskedread_table([DRY, DRY])

    def test_an_extra_rule_line_is_a_missed_known_answer(self):
        def add(d):
            (d / "rules.txt").write_text((d / "rules.txt").read_text() + "-a always,exit -F arch=b64 -S openat -F key=other\n")
        out = self.broken(add)
        self.assertEqual(out["known_answers_missed"], ["rules.txt has -a always,exit -F arch=b64 -S openat -F key=other"])

    def test_a_dry_run_on_another_kernel_stops_on_c(self):
        out = self.broken(lambda d: (d / "kernel.txt").write_text("7.3.7-arch1-1\n"))
        self.assertEqual(out["stop"], ["(c) kernels 7.3.7-arch1-1, not 7.3.6-arch1-1"])

    def test_output_that_is_not_a_read_line_is_stop_b_not_an_error(self):
        out = self.broken(lambda d: (d / "cc.out").write_text("Error: Sandbox is required\n"))
        self.assertEqual(out["unrun"], ["cc: no read line for other"])

    def test_two_read_lines_for_one_path_are_stop_b(self):
        out = self.broken(lambda d: (d / "none.out").write_text(f"{M}/other 0 6\n{M}/other 0 6\n"))
        self.assertEqual(out["unrun"], ["none: two read lines for other"])


@unittest.skipUnless(shutil.which("ausearch"), "ausearch is needed (CI installs auditd)")
class MaskedReadCounted(unittest.TestCase):
    def table(self, *kwargs_per_run, invalid=()):
        with tempfile.TemporaryDirectory() as t:
            dirs = [counted(Path(t, f"m15-{i}"), **kw) for i, kw in enumerate(kwargs_per_run, 1)]
            return recompute.maskedread_table(dirs, invalid)

    def test_two_runs_as_predicted(self):
        out = self.table({}, {})
        self.assertEqual((out["stop"], out["disagree"]), ([], []))
        self.assertEqual(out["cells"]["none"]["decoy"]["t1"], {"rc": 0, "bytes": 7, "key": True, "file": True})
        self.assertEqual(out["cells"]["srt"]["keyread"]["d2/t2"], {"rc": 1, "bytes": 0, "key": False, "file": False})

    def test_a_control_cell_without_the_key_stops_on_a(self):
        out = self.table({"control_key": False}, {})
        self.assertEqual(out["stop"], ["m15-1: (a) 4 known answers missed"])
        self.assertNotIn("cells", out)

    def test_one_run_or_an_invalid_one_stops_on_c(self):
        self.assertEqual(self.table({})["stop"], ["(c) 1 runs of 2, 0 invalid"])
        self.assertEqual(self.table({}, {}, invalid=["m15-3: no end line"])["stop"], ["(c) 2 runs of 2, 1 invalid"])

    def broken(self, change):
        with tempfile.TemporaryDirectory() as t:
            dirs = [counted(Path(t, f"m15-{i}")) for i in (1, 2)]
            change(dirs[0])
            return recompute.maskedread_table(dirs)

    def test_a_missing_target_line_is_stop_b(self):
        def drop(d):
            lines = (d / "srt.out").read_text().splitlines()
            (d / "srt.out").write_text("\n".join(lines[1:]) + "\n")
        self.assertEqual(self.broken(drop)["unrun"], ["srt: no read line for srt/decoy/t1"])

    def test_a_mask_not_in_effect_is_stop_b(self):
        def unmasked(d):
            out = (d / "cc.out").read_text().replace(f"{M}/cc/keyread/t1 0 0", f"{M}/cc/keyread/t1 0 7")
            (d / "cc.out").write_text(out.replace(f"{M}/cc/keyread/d2/t2 1 0", f"{M}/cc/keyread/d2/t2 0 7"))
        self.assertEqual(self.broken(unmasked)["unrun"], ["cc keyread t1: the mask was not in effect (exit 0, 7 bytes)",
                                                          "cc keyread d2/t2: the mask was not in effect (exit 0, 7 bytes)"])

    def test_claude_exiting_non_zero_in_a_counted_run_is_stop_b(self):
        out = self.broken(lambda d: (d / "cc.err").write_text("claude exit 1\n"))
        self.assertEqual(out["unrun"], ["cc: Claude Code did not exit 0"])

    def test_a_control_key_without_the_file_record_is_a_missed_known_answer(self):
        def parent_only(d):
            log = (d / "audit.log").read_text().replace(f'name="{M}/none/keyread/d2/t2"', f'name="{M}/none/keyread/d2/"')
            (d / "audit.log").write_text(log)
        out = self.broken(parent_only)
        self.assertEqual(len(out["known_answers_missed"]), 1)
        self.assertIn("'key': True, 'file': False", out["known_answers_missed"][0])

    def test_another_programs_keyed_event_is_listed_not_counted(self):
        def helper(d):
            with open(d / "audit.log", "a") as fh:
                fh.write(event(90, f"{M}/srt/decoy/t1", "m15decoy", exe="/usr/bin/bwrap"))
        with tempfile.TemporaryDirectory() as t:
            dirs = [counted(Path(t, f"m15-{i}")) for i in (1, 2)]
            for d in dirs:
                helper(d)
            out = recompute.maskedread_table(dirs)
        self.assertEqual(out["others"], [f"/usr/bin/bwrap m15decoy {M}/srt/decoy/t1"])
        self.assertEqual(out["cells"]["srt"]["decoy"]["t1"]["key"], False)

    def test_another_kernel_in_a_counted_run_stops_on_c(self):
        out = self.broken(lambda d: (d / "kernel.txt").write_text("6.1.0\n"))
        self.assertEqual(out["stop"], ["(c) kernels 6.1.0, 7.3.6-arch1-1, not 7.3.6-arch1-1"])

    def test_runs_that_disagree_leave_the_cell_uncounted(self):
        out = self.table({}, {"srt_key": True})
        self.assertEqual(out["disagree"], ["srt decoy t1", "srt decoy d2/t2", "srt keyread t1", "srt keyread d2/t2"])
        self.assertNotIn("srt", out["cells"])


if __name__ == "__main__":
    unittest.main()
