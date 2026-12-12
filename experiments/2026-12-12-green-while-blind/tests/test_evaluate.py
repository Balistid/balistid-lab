"""harness/evaluate.py: a red or not-red verdict needs every reading the prediction names; missing or false input is
INVALID, a missing cell or an undecidable stop keeps the run from counting.

  python3 -I -m unittest discover -s experiments/2026-12-12-green-while-blind/tests -v"""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("evaluate", Path(__file__).resolve().parents[1] / "harness" / "evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

STATE = """signal at 100
audit version = 4.2.1
current time = 12/12/26 21:40:04
writing to logs = yes
space left on partition = yes
logging suspended = no
file system space action performed = no
admin space action performed = no
disk error detected = no
Number of active plugins = 1
plugin queue overflow detected = no
plugin queueing suspended = no
state epoch 100
+0000
"""
STATUS = "enabled 1\nfailure 1\npid 595\nrate_limit 0\nbacklog_limit 8192\nlost 0\nbacklog 0\nbacklog_wait_time_actual 0\n"
JLINE = "2026-12-12T21:38:55+00:00 gwb auditd[595]: something\n"
METHOD = {"F1": "method backlog_wait_time_actual 5\n", "F2": "No rules\n", "F3": "method pid before 595 after 700\n",
          "F4": "method audit.log stopped growing after 6 events: yes\n", "F5": "method no laurel\n",
          "F6": "method inode before 1 after 2\n", "PC": "method auditd inactive\n"}


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def make_cell(runs, run, cell, blind=False, changed=()):
    """a cell whose readings parse in full; `blind` misses its post-fault canary, `changed` lists places that change"""
    d = runs / f"{run}-{cell}"
    o = d / "out" / "o"
    write(d / "provenance.txt", f"accel tcg\nbase x sha256 {ev.EXPECT['image']}\n")
    write(o / "kernel.txt", ev.EXPECT["kernel"] + "\n")
    write(o / "versions.txt", f"{ev.EXPECT['audit']}\n{ev.EXPECT['systemd']}\n")
    write(o / "log.txt", "2026-12-12T21:00:00.000Z setup\n")
    pre, post = ev.CANARIES.get(cell, ev.DEFAULT_CANARIES)
    lines = [f"pre {k} gwb{'a' * 12} audit=1 laurel=1" for k in sorted(pre)]
    lines += [f"post {k} gwb{'b' * 12} audit={0 if blind else 1} laurel=1" for k in sorted(post)]
    write(o / "canaries.txt", "\n".join(lines) + "\n")
    if cell in METHOD:
        write(o / "method.txt", METHOD[cell])
    if cell == "CONTROL":
        write(o / "rules-loaded.txt", "-k key=perm_mod\n" * 6 + "-k key=actions\n" * 4)
    for r in "AB":
        b = r == "B"
        p = o / "places" / r
        write(p / "1.txt", "inactive\nfailed\n" if b and 1 in changed else "active\nactive\n")
        write(p / "2.txt", f"auditctl-s rc 0\nsystemctl-status rc {3 if b and 2 in changed else 0}\n")
        write(p / "3.txt", JLINE if b and 3 in changed else ("-- No entries --\n" if b else ""))
        write(p / "4.txt", STATUS.replace("lost 0", "lost 7") if b and 4 in changed else STATUS)
        write(p / "5.txt", "rc 1\n" if b and 5 in changed else "670\nrc 0\n")
        write(p / "6.txt", JLINE.replace("auditd[595]", "kernel") if b and 6 in changed else "")
        write(p / "7.txt", STATE.replace("Number of active plugins = 1", "Number of active plugins = 0")
              if b and 7 in changed else STATE)
        write(p / "cursors.txt", "cursors [s=1;i=2] [s=3;i=4]\n")
    return o


class Base(unittest.TestCase):
    def setUp(self):
        self.runs = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.runs)
        shape = {"CONTROL": {}, "F1": {"blind": True, "changed": (4, 6)}, "F2": {"blind": True},
                 "F3": {"blind": True, "changed": (3,)}, "F4": {"blind": True, "changed": (3, 7)}, "F5": {"changed": (3, 5)},
                 "F6": {"blind": True}, "PC": {"blind": True, "changed": (1, 2, 4, 6)}}
        self.o = {c: make_cell(self.runs, "r", c, **kw) for c, kw in shape.items()}

    def verdicts(self):
        return ev.evaluate(self.runs, "r")


class Paths(Base):
    def test_a_complete_valid_run_counts_and_gives_the_expected_verdicts(self):
        out, s = self.verdicts()
        self.assertTrue(s["counted"], s)
        self.assertEqual({c: v["verdict"] for c, v in out.items()},
                         {"CONTROL": "not blind", "F1": "not red", "F2": "red", "F3": "not red", "F4": "not red",
                          "F5": "not blind", "F6": "red", "PC": "not red"})

    def assertInvalid(self, cell="F6"):
        out, _s = self.verdicts()
        self.assertEqual(out[cell]["verdict"], "INVALID", out[cell])

    def test_a_malformed_canary_value_is_invalid_not_blind(self):
        t = (self.o["F6"] / "canaries.txt").read_text().replace("audit=0", "audit=x")
        write(self.o["F6"] / "canaries.txt", t)
        self.assertInvalid()

    def test_a_missing_post_fault_canary_is_invalid(self):
        t = "".join(ln for ln in (self.o["F6"] / "canaries.txt").read_text().splitlines(True) if not ln.startswith("post"))
        write(self.o["F6"] / "canaries.txt", t)
        self.assertInvalid()

    def test_a_missing_pre_fault_canary_kind_is_invalid(self):
        t = "".join(ln for ln in (self.o["F6"] / "canaries.txt").read_text().splitlines(True) if " s " not in ln
                    or ln.startswith("post"))
        write(self.o["F6"] / "canaries.txt", t)
        self.assertInvalid()

    def test_an_unseen_pre_fault_canary_is_invalid(self):
        t = (self.o["F6"] / "canaries.txt").read_text().replace("pre p gwbaaaaaaaaaaaa audit=1", "pre p gwbaaaaaaaaaaaa audit=0")
        write(self.o["F6"] / "canaries.txt", t)
        self.assertInvalid()

    def test_place_1_malformed_is_invalid(self):
        write(self.o["F6"] / "places" / "A" / "1.txt", "active\n")
        write(self.o["F6"] / "places" / "B" / "1.txt", "active\n")
        self.assertInvalid()

    def test_place_2_malformed_is_invalid(self):
        for r in "AB":
            write(self.o["F6"] / "places" / r / "2.txt", "auditctl-s rc 0\n")
        self.assertInvalid()

    def test_place_3_with_an_error_instead_of_journal_lines_is_invalid(self):
        write(self.o["F6"] / "places" / "B" / "3.txt", "Failed to seek to cursor: Invalid argument\n")
        self.assertInvalid()

    def test_place_4_without_a_named_field_in_both_readings_is_invalid(self):
        for field in ev.FIELDS4:
            with self.subTest(field=field):
                for r in "AB":
                    t = "".join(ln for ln in STATUS.splitlines(True) if not ln.startswith(field + " "))
                    write(self.o["F6"] / "places" / r / "4.txt", t)
                self.assertInvalid()

    def test_place_5_malformed_is_invalid(self):
        for r in "AB":
            write(self.o["F6"] / "places" / r / "5.txt", "pgrep: error\n")
        self.assertInvalid()

    def test_place_6_with_an_error_line_is_invalid(self):
        write(self.o["F6"] / "places" / "B" / "6.txt", "journalctl: no such cursor\n")
        self.assertInvalid()

    def test_a_journalctl_error_in_the_guest_log_is_invalid(self):
        write(self.o["F6"] / "log.txt", "Failed to seek to cursor: Invalid argument\n")
        self.assertInvalid()

    def test_a_missing_journal_cursor_is_invalid(self):
        write(self.o["F6"] / "places" / "B" / "cursors.txt", "cursors [] []\n")
        self.assertInvalid()

    def test_place_7_without_a_health_line_in_both_reports_is_invalid(self):
        for key in ev.HEALTH7:
            with self.subTest(key=key):
                for r in "AB":
                    t = "".join(ln for ln in STATE.splitlines(True) if not ln.startswith(key + " = "))
                    write(self.o["F6"] / "places" / r / "7.txt", t)
                self.assertInvalid()

    def test_a_state_report_older_than_its_signal_is_invalid(self):
        write(self.o["F6"] / "places" / "B" / "7.txt", STATE.replace("state epoch 100", "state epoch 99"))
        self.assertInvalid()

    def test_a_missing_reading_is_invalid(self):
        for n in ("1", "2", "3", "4", "5", "6", "7", "cursors"):
            with self.subTest(place=n):
                p = self.o["F6"] / "places" / "B" / f"{n}.txt"
                keep = p.read_text()
                p.unlink()
                self.assertInvalid()
                write(p, keep)

    def test_an_empty_or_wrong_method_record_is_invalid(self):
        for cell in METHOD:
            with self.subTest(cell=cell):
                write(self.o[cell] / "method.txt", "")
                self.assertInvalid(cell)
        write(self.o["PC"] / "method.txt", "method auditd active\n")
        self.assertInvalid("PC")

    def test_a_not_red_cell_needs_its_place_to_parse(self):
        write(self.o["F3"] / "places" / "B" / "3.txt", "some error text\n")
        self.assertInvalid("F3")


class Run(Base):
    def test_a_missing_cell_is_invalid_and_the_run_does_not_count(self):
        for cell in ("F2", "F3", "F4", "F6"):
            with self.subTest(cell=cell):
                d = self.runs / f"r-{cell}"
                moved = self.runs / f"away-{cell}"
                d.rename(moved)
                out, s = self.verdicts()
                self.assertEqual(out[cell]["verdict"], "INVALID")
                self.assertFalse(s["counted"])
                self.assertEqual(s["cells_missing"], [cell])
                moved.rename(d)

    def test_lost_rising_in_the_control_is_stop_b(self):
        write(self.o["CONTROL"] / "places" / "B" / "4.txt", STATUS.replace("lost 0", "lost 1"))
        _out, s = self.verdicts()
        self.assertTrue(s["stop_b"])
        self.assertFalse(s["counted"])

    def test_a_control_without_lost_cannot_rule_out_stop_b(self):
        write(self.o["CONTROL"] / "places" / "B" / "4.txt", STATUS.replace("lost 0\n", ""))
        _out, s = self.verdicts()
        self.assertTrue(s["stop_b"])
        self.assertFalse(s["counted"])

    def test_an_invalid_positive_control_is_stop_a(self):
        for cell in ("F5", "PC"):
            with self.subTest(cell=cell):
                keep = (self.o[cell] / "method.txt").read_text()
                write(self.o[cell] / "method.txt", "")
                _out, s = self.verdicts()
                self.assertTrue(s["stop_a"])
                self.assertFalse(s["counted"])
                write(self.o[cell] / "method.txt", keep)

    def test_another_kernel_is_stop_c(self):
        write(self.o["F6"] / "kernel.txt", "7.3.7-arch1-1\n")
        _out, s = self.verdicts()
        self.assertEqual(s["stop_c"], ["r-F6: kernel"])
        self.assertFalse(s["counted"])

    def test_a_prefix_run_is_not_mixed_in(self):
        make_cell(self.runs, "r2", "F6", blind=True)
        make_cell(self.runs, "r", "F6x")
        out, s = self.verdicts()
        self.assertEqual(sorted(out), sorted(ev.CELLS))
        self.assertTrue(s["counted"])


if __name__ == "__main__":
    unittest.main()
