"""harness/table.py: runs agree cell by cell; an external verdict is only for F1 or F4 whose raw readings are absent.

  python3 -I -m unittest discover -s experiments/2026-12-12-green-while-blind/tests -v"""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


fx = load("fixtures", HERE / "test_evaluate.py")
table = load("table", HERE.parent / "harness" / "table.py")
SHAPE = {"CONTROL": {}, "F1": {"blind": True, "changed": (4, 6)}, "F2": {"blind": True},
         "F3": {"blind": True, "changed": (3,)}, "F4": {"blind": True, "changed": (3, 7)}, "F5": {"changed": (3, 5)},
         "F6": {"blind": True}, "PC": {"blind": True, "changed": (1, 2, 4, 6)}}


class Table(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        for run in ("a", "b", "c"):
            for cell, kw in SHAPE.items():
                fx.make_cell(self.d, run, cell, **kw)

    def test_three_agreeing_runs(self):
        r = table.rescore(self.d, ["a", "b", "c"])
        self.assertEqual((r["n"], r["red_of_counted"], r["disagree"]), (3, 1, []))
        self.assertEqual(r["cells"]["F6"], "red")

    def test_a_cell_that_differs_is_disagree(self):
        shutil.rmtree(self.d / "c-F3")
        fx.make_cell(self.d, "c", "F3", blind=True)
        r = table.rescore(self.d, ["a", "b", "c"])
        self.assertEqual(r["cells"]["F3"], "disagree")
        self.assertEqual(r["red_of_counted"], 1)

    def test_external_f1_f4_complete_a_run_and_are_listed(self):
        for cell in ("F1", "F4"):
            shutil.rmtree(self.d / f"c-{cell}")
        ext = {"c": {"F1": {"verdict": "not red"}, "F4": {"verdict": "not red"}}}
        r = table.rescore(self.d, ["a", "b", "c"], ext)
        self.assertEqual(r["n"], 3)
        self.assertEqual(r["not_recomputed"], ["c-F1", "c-F4"])
        self.assertTrue(r["per_run"]["c"]["cells"]["F1"]["external"])

    def test_external_is_refused_for_another_cell_or_a_present_one(self):
        with self.assertRaises(ValueError):
            table.rescore(self.d, ["a"], {"a": {"F1": {"verdict": "red"}}})   # F1's raw readings are there
        shutil.rmtree(self.d / "a-F6")
        with self.assertRaises(ValueError):
            table.rescore(self.d, ["a"], {"a": {"F6": {"verdict": "red"}}})

    def test_an_invalid_cell_keeps_its_run_out(self):
        (self.d / "c-F3" / "out" / "o" / "places" / "A" / "cursors.txt").write_text("")
        r = table.rescore(self.d, ["a", "b", "c"])
        self.assertEqual((r["n"], r["counted_runs"]), (2, ["a", "b"]))
        self.assertEqual(r["per_run"]["c"]["summary"]["cells_invalid"], ["F3"])

    def test_external_needs_a_verdict_and_a_named_run(self):
        shutil.rmtree(self.d / "c-F1")
        for bad in ("not red", {"verdict": "typo"}, {}):
            with self.assertRaises(ValueError):
                table.rescore(self.d, ["a", "b", "c"], {"c": {"F1": bad}})
        with self.assertRaises(ValueError):
            table.rescore(self.d, ["a", "b"], {"c": {"F1": {"verdict": "not red"}}})

    def test_a_run_that_does_not_count_stays_out(self):
        shutil.rmtree(self.d / "c-F2")
        r = table.rescore(self.d, ["a", "b", "c"])
        self.assertEqual((r["n"], r["counted_runs"]), (2, ["a", "b"]))


if __name__ == "__main__":
    unittest.main()
