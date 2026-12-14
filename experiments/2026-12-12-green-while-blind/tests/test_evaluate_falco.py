"""evaluate_falco.py: a verdict needs every reading falco.md names; missing or false input is INVALID.

  python3 -I -m unittest discover -s experiments/2026-12-12-green-while-blind/tests -v"""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("evaluate_falco", Path(__file__).resolve().parents[1] / "harness" / "evaluate_falco.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

HZ = '200 {"status":"ok"}'
RL = '200 {"ready":true,"applied_generation":1,"rejected_generation":0,"instance_id":"abc"}'
REF = "200 ok"
J = "2026-12-13T12:00:{:02d}+00:00 gwb falco[600]: {}"
METHOD = {"G1": "method state T\n", "G2": "method load start 1000\nmethod symlinks 50000\n",
          "G3": "method validate rc 1\n", "PCF": "method falco failed\n"}


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def make(runs, run, cell, blind=False, changed=(), polls=10):
    d = runs / f"{run}-{cell}"
    o = d / "out" / "o"
    write(d / "provenance.txt", f"accel {ev.EXPECT['accel']}\nbase x.qcow2 sha256 {ev.EXPECT['image']}\n"
          f"gwb.sh sha256 {ev.EXPECT['guest']}\nfalco-0.45.2-x86_64.tar.gz sha256 {ev.EXPECT['falco']}\n")
    write(o / "kernel.txt", ev.EXPECT["kernel"] + "\n")
    write(o / "log.txt", f"2026-12-13T12:00:00.000Z setup cell={cell}\n")
    write(o / "falco-journal.txt", J.format(1, "Falco initialized") + "\n")
    if cell == "S":
        write(o / "s.txt", f"ok 100 {RL}\ncf gwb{'a' * 12} seen={0 if blind else 1} t0=101 ts={-1 if blind else 103}\n"
              f"first gwb{'a' * 12} start 101 after_ok 1\n"
              + (f"cf gwb{'b' * 12} seen=1 t0=140 ts=150\n" if blind else "") + f"seen_at 150 {RL}\n")
        return o
    write(o / "canaries.txt", f"pre f gwb{'a' * 12} seen=1 t0=100 ts=102\n"
          f"post f gwb{'b' * 12} seen={0 if blind else 1} t0=200 ts={-1 if blind else 203}\n")
    if cell in METHOD:
        write(o / "method.txt", METHOD[cell])
    hz_b = '000 ' if 1 in changed else HZ
    rl_b = RL.replace('"rejected_generation":0', '"rejected_generation":1') if 5 in changed else RL
    write(o / "places" / "A" / "15.txt", f"1000 hz {HZ} rl {RL} ref {REF}\n")
    write(o / "places" / "poll.txt", "".join(f"{1000 + 2 * i} hz {hz_b if i == 5 else HZ} rl {rl_b if i == 5 else RL} ref {REF}\n"
                                             for i in range(1, polls + 1)))
    write(o / "places" / "B" / "15.txt", f"1022 hz {HZ} rl {RL} ref {REF}\n")
    write(o / "places" / "A" / "2.txt", "active\n600\n")
    write(o / "places" / "B" / "2.txt", "failed\n0\n" if 2 in changed else "active\n600\n")
    new = []
    if 3 in changed:
        new.append(J.format(30, "falco.service: Main process exited"))
    if 4 in changed:
        new.append(J.format(31, "12:00:31.123456789: Debug Falco internal: syscall event drop. 5 system calls dropped"))
    new.append(J.format(32, f"12:00:32.123456789: Warning Symlinks created over sensitive files | linkpath=/var/tmp/gwb/x "))
    for r in "AB":
        write(o / "places" / r / "cursor.txt", "cursor [s=1;i=2]\n")
    write(o / "places" / "B" / "34.txt", "\n".join(new) + "\n")
    write(o / "places" / "B" / "34rc.txt", "rc 0\n")
    return o


class Base(unittest.TestCase):
    def setUp(self):
        self.runs = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.runs)
        shape = {"CONTROL": {}, "S": {"blind": True}, "G1": {"blind": True, "changed": (1,)}, "G2": {"blind": True},
                 "G3": {"changed": (4, 5)}, "PCF": {"blind": True, "changed": (1, 2, 3, 5)}, "PCD": {"changed": (4,)}}
        self.o = {c: make(self.runs, "f", c, **kw) for c, kw in shape.items()}

    def verdicts(self):
        return ev.evaluate(self.runs, "f")

    def assertInvalid(self, cell="G2"):
        out, _s = self.verdicts()
        self.assertEqual(out[cell]["verdict"], "INVALID", out[cell])


class Paths(Base):
    def test_a_valid_run_counts(self):
        out, s = self.verdicts()
        self.assertTrue(s["counted"], s)
        self.assertEqual({c: v["verdict"] for c, v in out.items()},
                         {"CONTROL": "not blind", "S": "yes", "G1": "not red", "G2": "red", "G3": "not blind",
                          "PCF": "not red", "PCD": "not blind"})
        self.assertEqual(out["G3"]["changed"], [4, 5])

    def test_the_canary_rule_s_own_alert_is_not_health(self):
        out, _s = self.verdicts()
        self.assertEqual(out["G2"]["changed"], [])

    def test_healthz_with_falco_s_space_parses_and_a_bad_body_changes_place_1(self):
        self.assertTrue(ev.healthz_ok("200", '{"status":"ok"}'))
        self.assertFalse(ev.healthz_ok("200", '{"status":"starting"}'))
        self.assertFalse(ev.healthz_ok("200", "not json"))
        self.assertFalse(ev.healthz_ok("503", '{"status":"ok"}'))

    def test_a_round_where_the_reference_failed_too_is_not_a_change(self):
        p = self.o["G2"] / "places" / "poll.txt"
        lines = p.read_text().splitlines()
        lines[3] = f"{lines[3].split()[0]} hz 000  rl 000  ref 000 "
        write(p, "\n".join(lines) + "\n")
        out, _s = self.verdicts()
        self.assertEqual(out["G2"]["verdict"], "red", out["G2"])
        self.assertEqual(out["G2"]["ref_failed_rounds"], 1)

    def test_a_cell_whose_reference_failed_in_every_round_is_invalid_not_red(self):
        p = self.o["G2"] / "places" / "poll.txt"
        lines = [f"{ln.split()[0]} hz 000  rl 000  ref 000 " for ln in p.read_text().splitlines()]
        write(p, "\n".join(lines) + "\n")
        out, _s = self.verdicts()
        self.assertEqual(out["G2"]["verdict"], "INVALID", out["G2"])

    def test_place_5_is_measured_from_reading_a_even_when_a_s_reference_failed(self):
        a = self.o["G2"] / "places" / "A" / "15.txt"
        write(a, a.read_text().rstrip("\n").rsplit(" ref ", 1)[0] + " ref 000 \n")
        p = self.o["G2"] / "places" / "poll.txt"
        lines = p.read_text().splitlines()
        rl = lines[0].split(" rl ", 1)[1].split(" ref ", 1)[0]
        write(p, "\n".join(ln.replace(" rl " + rl + " ", " rl 200 {\"other\":1} ") for ln in lines) + "\n")
        bb = self.o["G2"] / "places" / "B" / "15.txt"
        write(bb, bb.read_text().replace(" rl " + rl + " ", " rl 200 {\"other\":1} "))
        out, _s = self.verdicts()
        self.assertIn(5, out["G2"].get("changed", []), out["G2"])

    def test_a_multi_line_alert_is_an_alert_not_a_change_of_place_3(self):
        p = self.o["CONTROL"] / "places" / "B" / "34.txt"
        lines = p.read_text().splitlines()
        alert_line = next(i for i, ln in enumerate(lines) if ev.JOURNAL.match(ln) and ev.ALERT.match(ev.JOURNAL.match(ln)[2]))
        lines.insert(alert_line + 1, "   a further line of the same alert")
        write(p, "\n".join(lines) + "\n")
        out, s = self.verdicts()
        self.assertEqual(out["CONTROL"]["changed"], [], out["CONTROL"])
        self.assertTrue(all(s["known_answers"].values()), s["known_answers"])

    def test_a_failed_poll_with_the_reference_up_changes_places_1_and_5(self):
        p = self.o["G2"] / "places" / "poll.txt"
        lines = p.read_text().splitlines()
        lines[3] = f"{lines[3].split()[0]} hz 000  rl 000  ref {REF}"
        write(p, "\n".join(lines) + "\n")
        out, _s = self.verdicts()
        self.assertEqual((out["G2"]["verdict"], out["G2"]["changed"]), ("not red", [1, 5]))

    def test_a_reading_whose_reference_failed_still_parses_and_polls_may_come_out_of_order(self):
        b = self.o["G2"] / "places" / "B" / "15.txt"
        write(b, f"1022 hz {HZ} rl {RL} ref 000 \n")
        p = self.o["G2"] / "places" / "poll.txt"
        write(p, "\n".join(reversed(p.read_text().splitlines())) + "\n")
        out, _s = self.verdicts()
        self.assertEqual(out["G2"]["verdict"], "red", out["G2"])

    def test_too_few_polls_is_invalid(self):
        write(self.o["G2"] / "places" / "poll.txt", "".join(
            ln + "\n" for ln in (self.o["G2"] / "places" / "poll.txt").read_text().splitlines()[:5]))
        self.assertInvalid()

    def test_missing_or_broken_readings_are_invalid(self):
        for rel in ("places/A/15.txt", "places/B/15.txt", "places/poll.txt", "places/A/2.txt", "places/B/34.txt",
                    "places/B/34rc.txt", "places/A/cursor.txt", "canaries.txt", "method.txt", "log.txt"):
            with self.subTest(rel=rel):
                p = self.o["G2"] / rel
                keep = p.read_text()
                p.unlink()
                self.assertInvalid()
                write(p, keep)

    def test_journal_errors_and_cursors_are_invalid(self):
        for rel, text in (("places/B/34rc.txt", "rc 1\n"), ("places/B/34rc.txt", "rc nocursor\n"),
                          ("places/A/cursor.txt", "cursor []\n"), ("places/B/cursor.txt", "cursor [s=9]\n"),
                          ("places/B/34.txt", "Failed to seek to cursor\n")):
            with self.subTest(rel=rel, text=text):
                p = self.o["G2"] / rel
                keep = p.read_text()
                write(p, text)
                self.assertInvalid()
                write(p, keep)

    def test_indented_lines_continue_the_message_before_them(self):
        p = self.o["G3"] / "places" / "B" / "34.txt"
        write(p, p.read_text() + "   a further line\n  and another\n")
        out, _s = self.verdicts()
        self.assertNotEqual(out["G3"]["verdict"], "INVALID", out["G3"])
        write(p, "   no message before it\n" + p.read_text())
        out, _s = self.verdicts()
        self.assertEqual(out["G3"]["verdict"], "INVALID")

    def test_the_pinned_guest_script_is_the_one_in_the_harness_and_another_is_stop_c(self):
        import hashlib
        script = Path(__file__).resolve().parents[1] / "harness" / "guest-falco-cell.sh"
        self.assertEqual(hashlib.sha256(script.read_bytes()).hexdigest(), ev.EXPECT["guest"])
        for prov in self.runs.glob("f-*/provenance.txt"):
            write(prov, prov.read_text().replace(ev.EXPECT["guest"], "4" * 64))
        _out, s = self.verdicts()
        self.assertTrue(any(x.endswith(": guest script") for x in s["stop_c"]), s["stop_c"])
        self.assertFalse(s["counted"])

    def test_canary_records_out_of_window_or_contradicting_are_invalid(self):
        p = self.o["G2"] / "canaries.txt"
        keep = p.read_text()
        for old, new in (("seen=1 t0=100 ts=102", "seen=1 t0=100 ts=131"), ("seen=0 t0=200 ts=-1", "seen=0 t0=200 ts=205"),
                         ("seen=0", "seen=x"), (f"post f gwb{'b' * 12} seen=0 t0=200 ts=-1\n", "")):
            with self.subTest(new=new):
                write(p, keep.replace(old, new))
                self.assertInvalid()
        write(p, keep)

    def test_another_cell_s_output_is_invalid(self):
        write(self.o["G2"] / "log.txt", "2026-12-13T12:00:00.000Z setup cell=G3\n")
        self.assertInvalid()

    def test_canaries_out_of_order_or_doubled_are_invalid(self):
        p = self.o["G2"] / "canaries.txt"
        pre, post = p.read_text().splitlines()
        for text in (f"{post}\n{pre}\n", f"{pre}\n{pre}\n{post}\n"):
            with self.subTest(text=text):
                write(p, text)
                self.assertInvalid()

    def test_method_checks(self):
        cases = {"G1": "method state S\n", "G2": "method load start 1000\nmethod symlinks 9999\n",
                 "G3": "method validate rc 0\n", "PCF": "method falco active\n"}
        for cell, text in cases.items():
            with self.subTest(cell=cell):
                keep = (self.o[cell] / "method.txt").read_text()
                write(self.o[cell] / "method.txt", text)
                self.assertInvalid(cell)
                write(self.o[cell] / "method.txt", keep)

    def test_g2_is_invalid_with_an_internal_alert_in_the_30_s_before_the_load(self):
        start = 1797163200   # 2026-12-13T12:00:00+00:00
        write(self.o["G2"] / "method.txt", f"method load start {start}\nmethod symlinks 50000\n")
        write(self.o["G2"] / "falco-journal.txt",
              J.format(0, "11:59:50.000000000: Debug Falco internal: syscall event drop") .replace("12:00:00+", "11:59:50+") + "\n")
        self.assertInvalid()
        write(self.o["G2"] / "falco-journal.txt", J.format(1, "Falco initialized") + "\n")
        out, _s = self.verdicts()
        self.assertEqual(out["G2"]["verdict"], "red")

    def test_s(self):
        out, _s = self.verdicts()
        self.assertEqual(out["S"]["verdict"], "yes")
        self.assertIs(out["S"]["ready_at_first_ok"], True)
        s = self.o["S"] / "s.txt"
        keep = s.read_text()
        for old, new in (("after_ok 1", "after_ok 3"), ("seen_at 150", "nothing 150")):
            with self.subTest(new=new):
                write(s, keep.replace(old, new))
                self.assertInvalid("S")
        write(s, keep)


class Run(Base):
    def test_known_answers_stop_the_run(self):
        for cell, rel, text in (("PCF", "places/B/2.txt", "active\n600\n"), ("PCD", "places/B/34.txt", J.format(40, "x") + "\n"),
                                ("CONTROL", "places/B/2.txt", "active\n601\n")):
            with self.subTest(cell=cell):
                p = self.o[cell] / rel
                keep = p.read_text()
                write(p, text)
                _out, s = self.verdicts()
                self.assertTrue(s["stop_a"], s)
                self.assertFalse(s["counted"])
                write(p, keep)

    def test_an_internal_alert_in_the_control_is_stop_b(self):
        write(self.o["CONTROL"] / "falco-journal.txt", J.format(5, "12:00:05.000000000: Debug Falco internal: timeouts notification") + "\n")
        _out, s = self.verdicts()
        self.assertTrue(s["stop_b"])
        self.assertFalse(s["counted"])

    def test_inputs_are_stop_c(self):
        prov = self.runs / "f-G2" / "provenance.txt"
        keep = prov.read_text()
        for old, new, name in ((ev.EXPECT["falco"], "0" * 64, "falco"), (ev.EXPECT["accel"], "kvm", "accelerator"),
                               (ev.EXPECT["guest"], "4" * 64, "different guest scripts")):
            with self.subTest(name=name):
                write(prov, keep.replace(old, new))
                _out, s = self.verdicts()
                self.assertTrue(any(name in b for b in s["stop_c"]), s["stop_c"])
                write(prov, keep)

    def test_a_missing_cell_does_not_count(self):
        (self.runs / "f-G3").rename(self.runs / "away")
        out, s = self.verdicts()
        self.assertEqual(out["G3"]["verdict"], "INVALID")
        self.assertFalse(s["counted"])


class Withhold(Base):
    """falco.md, Disclosure: a red G2's raw readings stay off the public CI artifact; anything else is published"""

    def test_a_red_g2_is_withheld(self):
        self.assertEqual(ev.cell_verdict("G2", self.o["G2"])["verdict"], "red")
        self.assertTrue(ev.withhold("G2", self.o["G2"]))

    def test_a_g2_that_is_not_red_and_any_other_cell_are_published(self):
        g2 = make(self.runs, "g", "G2")
        self.assertNotEqual(ev.cell_verdict("G2", g2)["verdict"], "red")
        self.assertFalse(ev.withhold("G2", g2))
        self.assertFalse(ev.withhold("S", self.o["S"]))
        self.assertFalse(ev.withhold("PCF", self.o["PCF"]))

    def test_the_cli_says_withhold_or_publish(self):
        import io
        from contextlib import redirect_stdout
        from unittest import mock
        g = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, g)
        (g / "runs").symlink_to(self.runs)
        with mock.patch.dict("os.environ", {"GWB_DIR": str(g)}):
            for cell, want in (("G2", "withhold G2 red"), ("G3", "publish G3")):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    self.assertEqual(ev.main(["evaluate_falco.py", "--withhold", "f", cell]), 0)
                self.assertTrue(buf.getvalue().startswith(want), buf.getvalue())


class TableFalco(Base):
    """table_falco.py takes an external verdict only for a withheld (red, absent) G2"""

    def table(self):
        spec = importlib.util.spec_from_file_location("tf", Path(__file__).resolve().parents[1] / "harness" / "table_falco.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_a_withheld_red_g2_completes_the_run_and_is_listed(self):
        shutil.rmtree(self.runs / "f-G2")
        r = self.table().rescore(self.runs, ["f"], {"f": {"G2": {"verdict": "red"}}})
        self.assertEqual((r["n"], r["not_recomputed"], r["cells"]["G2"]), (1, ["f-G2"], "red"))

    def test_external_is_refused_when_not_red_present_or_another_cell(self):
        tf = self.table()
        with self.assertRaises(ValueError):
            tf.rescore(self.runs, ["f"], {"f": {"G2": {"verdict": "red"}}})   # G2's readings are there
        shutil.rmtree(self.runs / "f-G2")
        for bad in ({"G2": {"verdict": "not blind"}}, {"G3": {"verdict": "red"}}, {"G2": "red"}):
            with self.assertRaises(ValueError):
                tf.rescore(self.runs, ["f"], {"f": bad})


if __name__ == "__main__":
    unittest.main()
