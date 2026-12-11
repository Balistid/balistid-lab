"""The blue-rules-refused table (sandbox-walls, predictions/blue-rules-refused.md) on synthetic guest audit logs."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recompute  # noqa: E402
from capture import whole  # noqa: E402

EXE = {"write": "/usr/bin/cp", "chmod": "/usr/bin/chmod"}
NR = {"write": 257, "chmod": 268}   # openat, fchmodat on x86_64
ERR = {"dac": {"write": -13, "chmod": -1}, "landlock": {"write": -13}, "erofs": {"write": -30, "chmod": -30}}
CASES = ("control", "dac", "landlock", "erofs")
FORMS = {"path": "b14path", "dir": "b14dir"}
RULES = [f"-w /tmp/b14/{c}/{f} -p wa -k b14{form}" for c in CASES   # auditctl -l lists path= and dir= as -w
         for form, f in (("path", "path/f"), ("dir", "dir"))] + \
    ["-a always,exit -F arch=b64 -S openat,fchmodat,fchmodat2 -F success=0 -F key=b14fail"]


def event(serial, case, form, attempt, key, a2="201", err=None, name=None, exe=None):
    stamp = f"msg=audit(1796306361.{serial:03d}:{serial})"
    err = ERR.get(case, {}).get(attempt) if err is None else err
    result = f"success=no exit={err}" if err else "success=yes exit=0"
    lines = [f"type=SYSCALL {stamp}: arch=c000003e syscall={NR[attempt]} {result} a0=ffffff9c a1=55e7 a2={a2} a3=0 "
             f"items=1 ppid=1 pid=2 auid=0 uid=0 gid=0 euid=0 suid=0 fsuid=0 egid=0 sgid=0 fsgid=0 "
             f'tty=(none) ses=1 comm="x" exe="{exe or EXE[attempt]}" key="{key}"', f'type=CWD {stamp}: cwd="/"',
             f'type=PATH {stamp}: item=0 name="{name or f"/tmp/b14/{case}/{form}/f"}" inode=2 dev=00:1e '
             f"mode=0100644 ouid=0 ogid=0 rdev=00:00 nametype=NORMAL cap_fp=0 cap_fi=0 cap_fe=0 cap_fver=0 cap_frootid=0"]
    return "\n".join(lines) + "\n"


def run(override=None, a2="201"):
    """every cell as predicted: the form's key; override maps (case, form, attempt) to another key; a2 the writes'
    open flags (201: O_WRONLY|O_TRUNC)"""
    events, rcs, n = [], [], 0
    for case in CASES:
        for form, key in FORMS.items():
            for attempt in ("write", "chmod"):
                n += 1
                events.append(event(n, case, form, attempt, (override or {}).get((case, form, attempt), key),
                                    a2 if attempt == "write" else "201"))
                rcs.append(f"{case} {form} {attempt} {1 if ERR.get(case, {}).get(attempt) else 0}\n")
    return events, rcs


def write_run(d, events, rcs, rules=RULES, kernel="7.3.6-arch1-1"):
    d.mkdir()
    (d / "audit.log").write_text(whole(events, 9, kernel))
    (d / "rcs.txt").write_text("".join(rcs))
    (d / "rules.txt").write_text("\n".join(rules) + "\n")
    (d / "kernel.txt").write_text(kernel + "\n")
    (d / "lsm.txt").write_text("capability,landlock\n")
    return d


@unittest.skipUnless(shutil.which("ausearch"), "ausearch is needed (CI installs auditd)")
class BlueRules(unittest.TestCase):
    def table(self, *runs, check_flags=False, invalid=(), kernels=None):
        with tempfile.TemporaryDirectory() as t:
            dirs = [write_run(Path(t, f"b14-{i}"), *r, kernel=(kernels or {}).get(i, "7.3.6-arch1-1"))
                    for i, r in enumerate(runs, 1)]
            return recompute.bluerules_table(dirs, check_flags, invalid)

    def three(self, *args, **kwargs):
        return self.table(run(*args), run(*args), run(*args), **kwargs)

    def test_three_runs_as_predicted_count_every_cell(self):
        out = self.three()
        self.assertEqual((out["stop"], out["disagree"], out["n"]), ([], [], 3))
        self.assertEqual(out["cells"]["landlock"]["path"]["write"],
                         {"rc": 1, "key": True, "file": True, "paths": [["landlock/path/f", "NORMAL"]]})
        self.assertEqual(out["cells"]["landlock"]["path"]["chmod"]["rc"], 0)
        self.assertEqual(sum(len(a) for f in out["cells"].values() for a in f.values()), 16)

    def test_a_refused_write_without_the_key_is_a_cell_not_a_stop(self):
        out = self.three({("erofs", "path", "write"): "b14fail"})
        self.assertEqual(out["stop"], [])
        self.assertEqual(out["cells"]["erofs"]["path"]["write"],
                         {"rc": 1, "key": False, "file": False, "paths": [["erofs/path/f", "NORMAL"]]})

    def test_fewer_than_three_runs_stop_on_c(self):
        out = self.table(run(), run())
        self.assertEqual(out["stop"], ["(c) 2 runs of 3, 0 invalid, kernels 7.3.6-arch1-1"])
        self.assertNotIn("cells", out)

    def test_an_invalid_run_stops_on_c(self):
        self.assertEqual(self.three(invalid=["b14-4: no end line"])["stop"],
                         ["(c) 3 runs of 3, 1 invalid, kernels 7.3.6-arch1-1"])

    def test_another_kernel_stops_on_c(self):
        out = self.table(run(), run(), run(), kernels={2: "6.1.0"})
        self.assertEqual(out["stop"], ["(c) 3 runs of 3, 0 invalid, kernels 6.1.0, 7.3.6-arch1-1"])

    def test_a_control_cell_without_the_key_stops_and_reports_no_cells(self):
        out = self.table(run({("control", "dir", "chmod"): "other"}))
        self.assertEqual(out["stop"], ["b14-1: (a) 1 known answers missed"])
        self.assertNotIn("cells", out)

    def test_the_landlock_chmod_is_a_known_answer(self):
        out = self.table(run({("landlock", "path", "chmod"): "b14fail"}))
        self.assertEqual(out["known_answers_missed"], ["landlock path chmod: no event with the key b14path"])

    def test_a_missing_or_widened_rule_stops_the_run(self):
        for rules, miss in ((RULES[1:], "rules.txt lacks -w /tmp/b14/control/path/f -p wa -k b14path"),
                            ([r.replace("control/path/f -p wa", "control/path/f -p r") for r in RULES],
                             "rules.txt lacks -w /tmp/b14/control/path/f -p wa -k b14path"),
                            (RULES[:-1], "rules.txt lacks the failure rule")):
            events, rcs = run()
            with tempfile.TemporaryDirectory() as t:
                out = recompute.bluerules_table([write_run(Path(t, "b14-1"), events, rcs, rules=rules)])
            self.assertEqual(out["known_answers_missed"], [miss])

    def test_an_attempt_that_was_not_refused_stops_the_run(self):
        events, rcs = run()
        rcs = [r.replace("erofs dir chmod 1", "erofs dir chmod 0") for r in rcs]
        out = self.table((events, rcs))
        self.assertEqual(out["unrefused"], ["erofs dir chmod: no refused call in the log (exit status 0)"])

    def test_runs_that_disagree_leave_the_cell_uncounted(self):
        out = self.table(run(), run({("dac", "path", "write"): "b14fail"}), run())
        self.assertEqual(out["disagree"], ["dac path write"])
        self.assertNotIn("write", out["cells"]["dac"]["path"])

    def test_a_keyed_event_without_the_file_has_no_file_record(self):
        events, rcs = run()
        events = [e.replace('name="/tmp/b14/dac/dir/f"', 'name="/tmp/b14/dac/dir/"') for e in events]
        out = self.table((events, rcs), (events, rcs), (events, rcs))
        self.assertEqual(out["cells"]["dac"]["dir"]["write"]["file"], False)

    def test_a_refused_cell_takes_its_key_from_the_refused_call_only(self):
        events, rcs = run({("dac", "path", "write"): "b14fail"})
        events.append(event(99, "dac", "path", "write", "b14path", err=0))   # a later open that succeeded
        out = self.table((events, rcs), (events, rcs), (events, rcs))
        self.assertEqual(out["cells"]["dac"]["path"]["write"]["key"], False)

    def test_two_rcs_lines_for_one_cell_are_an_error(self):
        events, rcs = run()
        with tempfile.TemporaryDirectory() as t:
            d = write_run(Path(t, "b14-1"), events, rcs + ["control path write 0\n"])
            with self.assertRaises(ValueError):
                recompute.bluerules_table([d])

    def test_no_run_or_one_run_twice_is_not_a_result(self):
        with self.assertRaises(ValueError):
            recompute.bluerules_table([])
        with tempfile.TemporaryDirectory() as t:
            d = write_run(Path(t, "b14-1"), *run())
            with self.assertRaises(ValueError):
                recompute.bluerules_table([d, d, d])

    def test_v2_needs_o_trunc_without_o_creat_on_every_write(self):
        self.assertEqual(self.three(check_flags=True)["stop"], [])
        out = self.table(run(a2="241"), check_flags=True)   # O_WRONLY|O_CREAT|O_TRUNC
        self.assertEqual(out["stop"], ["b14-1: (a) 8 known answers missed"])
        self.assertIn("dac path write: an open without O_TRUNC or with O_CREAT", out["known_answers_missed"])

    def test_v1_does_not_check_the_open_flags(self):
        self.assertEqual(self.three(None, "241")["stop"], [])

    def test_v2_needs_o_trunc(self):
        self.assertEqual(self.table(run(a2="1"), check_flags=True)["stop"], ["b14-1: (a) 8 known answers missed"])

    def test_a_copied_run_is_not_a_second_boot(self):
        with tempfile.TemporaryDirectory() as t:
            d = write_run(Path(t, "b14-1"), *run())
            copies = [Path(shutil.copytree(d, Path(t, f"b14-{i}"))) for i in (2, 3)]
            with self.assertRaisesRegex(ValueError, "one boot counts once"):
                recompute.bluerules_table([d, *copies])

    def test_a_run_both_counted_and_invalid_is_an_error(self):
        with tempfile.TemporaryDirectory() as t:
            dirs = [write_run(Path(t, f"2026-12-09-blue-rules-refused-b14{i}"), *run()) for i in (2, 3, 4)]
            for entry in ("b143: did not boot", "2026-12-09-blue-rules-refused-b143: did not boot"):
                with self.assertRaisesRegex(ValueError, "b143 is both counted and invalid"):
                    recompute.bluerules_table(dirs, invalid=[entry])
            self.assertEqual(recompute.bluerules_table(dirs, invalid=["b14: x"])["n"], 3)   # another run's name

    def test_a_kernel_file_that_is_not_the_boots_kernel_stops_on_c(self):
        with tempfile.TemporaryDirectory() as t:
            dirs = [write_run(Path(t, f"b14-{i}"), *run(), kernel="7.3.7-arch1-1") for i in (1, 2, 3)]
            for d in dirs:
                (d / "kernel.txt").write_text("7.3.6-arch1-1\n")
            out = recompute.bluerules_table(dirs)
        self.assertIn("b14-1: (c) the audit log: auditd started on kernel 7.3.7-arch1-1, not 7.3.6-arch1-1", out["stop"])

    def test_a_refusal_of_another_layer_gives_the_cell_nothing(self):
        events, rcs = run({("erofs", "path", "write"): "b14fail"})
        events.append(event(99, "erofs", "path", "write", "b14path", err=-13))   # EACCES, keyed, beside the EROFS one
        out = self.table((events, rcs), (events, rcs), (events, rcs))
        self.assertEqual((out["stop"], out["cells"]["erofs"]["path"]["write"]["key"]), ([], False))

    def test_another_rule_or_order_stops_the_run(self):
        other = "-a always,exit -F arch=b64 -S openat,fchmodat -F key=b14path"
        for rules in ([other, *RULES], [*RULES[-2::-1], RULES[-1]], [RULES[0], *RULES]):
            events, rcs = run()
            with tempfile.TemporaryDirectory() as t:
                out = recompute.bluerules_table([write_run(Path(t, "b14-1"), events, rcs, rules=rules)])
            self.assertEqual(out["known_answers_missed"], ["rules.txt has another rule, or one twice or out of order"])

    def test_an_audit_log_cut_short_stops_on_c(self):
        with tempfile.TemporaryDirectory() as t:
            dirs = [write_run(Path(t, f"b14-{i}"), *run()) for i in (1, 2, 3)]
            log = dirs[1] / "audit.log"
            log.write_text("".join(log.read_text().splitlines(keepends=True)[:-2]))   # the last removal, both records
            out = recompute.bluerules_table(dirs)
        self.assertEqual(out["stop"], ["b14-2: (c) the audit log: it does not add 9 rules and end with their removal"])
        self.assertNotIn("cells", out)

    def test_another_program_or_file_or_errno_is_not_the_attempt(self):
        for change in ({"exe": "/usr/bin/touch"}, {"name": "/tmp/b14/erofs/path/sibling"}, {"err": -13}):
            events, rcs = run()
            at = 12   # the erofs path write
            self.assertIn("/tmp/b14/erofs/path/f", events[at])
            events[at] = event(99, "erofs", "path", "write", "b14path", **change)
            out = self.table((events, rcs))
            self.assertEqual(out["unrefused"], ["erofs path write: no refused call in the log (exit status 1)"], change)

    def test_a_known_success_that_exited_non_zero_is_a_missed_known_answer(self):
        events, rcs = run()
        rcs = [r.replace("landlock dir chmod 0", "landlock dir chmod 1") for r in rcs]
        self.assertEqual(self.table((events, rcs))["known_answers_missed"], ["landlock dir chmod: exit status 1"])

    def test_the_failure_rule_must_be_the_harness_rule_and_last(self):
        events, rcs = run()
        for rules in (RULES[-1:] + RULES[:-1], RULES[:-1] + [RULES[-1].replace("openat,fchmodat,fchmodat2", "execve")]):
            with tempfile.TemporaryDirectory() as t:
                out = recompute.bluerules_table([write_run(Path(t, "b14-1"), events, rcs, rules=rules)])
            self.assertEqual(out["known_answers_missed"], ["rules.txt lacks the failure rule"])

    def test_a_member_named_twice_or_of_another_type_fails_the_file(self):
        with tempfile.TemporaryDirectory() as t:
            names = [write_run(Path(t, f"b14-{i}"), *run()).name for i in (1, 2, 3)]
            good = {"rule": "predictions/blue-rules-refused.md", "runs": names, "invalid": []}
            good |= recompute.bluerules_table([Path(t, n) for n in names])
            f = Path(t, "x-bluerules.json")
            f.write_text(json.dumps(good))
            self.assertEqual(recompute.bluerules(f, None), 0)
            f.write_text(json.dumps(good).replace('"n": 3', '"n": 9, "n": 3'))
            self.assertEqual(recompute.bluerules(f, None), 2)
            f.write_text(json.dumps(good).replace('"key": true', '"key": 1', 1))
            self.assertEqual(recompute.bluerules(f, None), 1)


if __name__ == "__main__":
    unittest.main()
