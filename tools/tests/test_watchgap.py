"""The audit-watch-denied table (sandbox-walls, predictions/audit-watch-denied.md) on synthetic guest audit logs."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recompute  # noqa: E402
from capture import whole  # noqa: E402

NR = {"unlinkat": 263, "renameat2": 316}
GAP, FAIL = "gap", "gapfail"
CASES = ("control", "dac", "landlock", "erofs")
RULES = [f"-w /tmp/gap/{c}/{f} -p wa -k gap" for c in CASES for f in ("u", "r")] + \
    ["-a always,exit -F arch=b64 -S rename,unlink,unlinkat,renameat,renameat2 -F success=0 -F key=gapfail"]
RCS = {"control": 0, "dac": 1, "landlock": 1, "erofs": 1}


def event(serial, case, syscall, key, child=True, err=None, exe=None):
    """one event as the guest's auditd wrote it in runs gap2 and gap3: one key, that of the rule added earlier"""
    stamp = f"msg=audit(1796306361.{serial:03d}:{serial})"
    result = f"success=no exit={-13 if err == 'EACCES' else -30}" if err else "success=yes exit=0"
    names = [(f"/tmp/gap/{case}/", "PARENT")] + ([(f"/tmp/gap/{case}/u", "DELETE")] if child else [])
    exe = exe or {"unlinkat": "/usr/bin/rm", "renameat2": "/usr/bin/mv"}[syscall]
    lines = [f"type=SYSCALL {stamp}: arch=c000003e syscall={NR[syscall]} {result} a0=ffffff9c a1=55e7 a2=0 a3=0 "
             f"items={len(names)} ppid=1 pid=2 auid=0 uid=0 gid=0 euid=0 suid=0 fsuid=0 egid=0 sgid=0 fsgid=0 "
             f'tty=(none) ses=1 comm="x" exe="{exe}" key="{key}"', f'type=CWD {stamp}: cwd="/"']
    for i, (name, kind) in enumerate(names):
        lines.append(f'type=PATH {stamp}: item={i} name="{name}" inode=2 dev=00:1e mode=0100644 ouid=0 ogid=0 '
                     f"rdev=00:00 nametype={kind} cap_fp=0 cap_fi=0 cap_fe=0 cap_fver=0 cap_frootid=0")
    return "\n".join(lines) + "\n"


def run(dac=GAP, landlock=FAIL, erofs_err="EROFS"):
    events, n = [], 0
    for case, key, err, child in (("control", GAP, None, True), ("dac", dac, "EACCES", True),
                                  ("landlock", landlock, "EACCES", False), ("erofs", FAIL, erofs_err, False)):
        for syscall in ("unlinkat", "renameat2"):
            n += 1
            events.append(event(n, case, syscall, key, child=child, err=err))
    return events


@unittest.skipUnless(shutil.which("ausearch"), "ausearch is needed (CI installs auditd)")
class WatchGap(unittest.TestCase):
    def table(self, events, rcs=RCS, rules=RULES, cut=None):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "audit.log").write_text("".join(whole(events, len(RULES)).splitlines(True)[:cut]))
            Path(d, "rcs.txt").write_text("".join(f"{c} {call} {rc}\n" for c, rc in rcs.items() for call in ("rm", "mv")))
            Path(d, "rules.txt").write_text("\n".join(rules) + "\n")
            Path(d, "kernel.txt").write_text("7.3.6-arch1-1\n")
            Path(d, "lsm.txt").write_text("capability,landlock\n")
            return recompute.watchgap_table(Path(d))

    def test_a_watch_key_on_dac_and_only_the_failure_rule_on_landlock(self):
        out = self.table(run())
        self.assertEqual(out["stop"], [])
        self.assertEqual((out["table"]["dac"]["rm"]["watch_key"], out["table"]["dac"]["rm"]["fail_key"]), (True, False))
        self.assertEqual(out["table"]["landlock"]["mv"], {"rc": 1, "watch_key": False, "fail_key": True,
                                                          "paths": [["landlock", "PARENT"]]})
        self.assertEqual(out["kernel"], "7.3.6-arch1-1")

    def test_a_dac_refusal_without_the_watch_key_stops_the_run(self):
        out = self.table(run(dac=FAIL))
        self.assertEqual(out["stop"], ["(a) 2 known answers missed"])
        self.assertNotIn("table", out)

    def test_a_missing_watch_rule_stops_the_run(self):
        out = self.table(run(), rules=RULES[1:])
        self.assertEqual(out["known_answers_missed"], ["rules.txt lacks -w /tmp/gap/control/u -p wa -k gap"])

    def test_a_failed_control_stops_the_run(self):
        out = self.table(run(), rcs=RCS | {"control": 1})
        self.assertEqual(out["known_answers_missed"], ["control rm: exit status 1", "control mv: exit status 1"])

    def test_a_refused_case_without_a_refusal_in_the_log_stops_the_run(self):
        out = self.table([e for e in run() if "/tmp/gap/erofs" not in e])
        self.assertEqual(out["stop"], ["(b) 2 refused cases not refused"])

    def test_a_refused_case_that_succeeded_stops_the_run(self):
        out = self.table(run(), rcs=RCS | {"erofs": 0})
        self.assertEqual(out["stop"], ["(b) 2 refused cases not refused"])

    def test_another_program_or_error_is_not_the_refused_call(self):
        rest = [e for e in run() if "/tmp/gap/erofs" not in e]
        for other in ({"exe": "/usr/bin/touch", "err": "EROFS"}, {"err": "EACCES"}):
            calls = [event(1, "erofs", s, FAIL, child=False, **other) for s in ("unlinkat", "renameat2")]
            self.assertEqual(self.table(rest + calls)["stop"], ["(b) 2 refused cases not refused"], other)

    def test_a_second_call_in_a_case_stops_the_run(self):
        out = self.table([*run(), event(1, "landlock", "unlinkat", GAP, err="EACCES")])
        self.assertEqual(out["known_answers_missed"], ["landlock rm: 2 calls in the log, not one"])

    def test_a_log_cut_short_stops_the_run(self):
        out = self.table(run(), cut=-4)   # the last two removals
        self.assertEqual([s[:14] for s in out["stop"]], ["the audit log:"])
        self.assertNotIn("table", out)


if __name__ == "__main__":
    unittest.main()
