#!/usr/bin/env python3
# Existing tool: unittest (https://docs.python.org/3/library/unittest.html): it runs these cases
"""python3 -I -m unittest discover -s experiments/2026-12-25-codex-project-config/tests"""
import csv
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "harness"))
import cage
import count
import limits


class Page(unittest.TestCase):
    page = (HERE / "README.md").read_text()

    def test_numbers_and_answers_are_those_of_the_data(self):
        p = subprocess.run([sys.executable, "-I", HERE / "harness/count.py"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_every_case_was_tried_both_ways(self):
        want = {(how, setup, project) for how in ("codex sandbox", "codex exec") for setup in cage.SETUPS for project in cage.PROJECTS}
        self.assertEqual(set(count.cage()), want)

    def test_the_printed_table_is_the_measured_one(self):
        rows = [[re.sub(r"[*`]", "", c).strip() for c in line.split("|")[1:-1]] for line in self.page.splitlines() if re.match(r"\| (no file|`(sandbox_mode|default_permissions) = )", line)]
        self.assertEqual(len(rows), 5)
        setups = ("rule, project trusted", "rule, project not trusted", "rule also on the command line", "rule also in requirements.toml")
        for name, *answers in rows:
            project = re.sub(r'[="]', "", name).replace("  ", " ")
            self.assertEqual(answers, [count.cage()["codex exec", s, project] for s in setups], name)

    def test_the_printed_option_is_the_tried_one(self):
        self.assertIn("codex -c '{}'".format(cage.ON_THE_LINE[1].replace("project-edit", "my-rules")), self.page)

    def test_the_limits_are_the_measured_ones(self):
        got = {r["case"]: r["possible"] for r in csv.DictReader((HERE / "results/limits.csv").read_text().splitlines())}
        closed = {"a second rule, for secrets/", ".env four folders down", "sandbox_mode read-only in the user's own file"}
        self.assertEqual(set(got), {*limits.READS, *limits.WRITES})
        self.assertEqual(got, {case: "no" if case in closed else "yes" for case in got})

    def test_no_message_named_the_lost_rule(self):
        rows = list(csv.DictReader((HERE / "results/cage.csv").read_text().splitlines()))
        self.assertEqual({r["Codex's messages name"] for r in rows if r["setup"] == "rule, project trusted" and r["how"] == "codex exec"}, {""})


class Count(unittest.TestCase):
    def test_only_a_valid_line_at_the_top_counts(self):
        for text, mode in (('sandbox_mode = "read-only"', "read-only"), ('# sandbox_mode = "read-only"', "none"), ('[profiles.x]\nsandbox_mode = "read-only"', "none"),
                           ('sandbox_mode = "yolo"', "other"), ("sandbox_mode = [", "not readable")):
            self.assertEqual(count.row(text)[0], mode, text)

    def test_the_data_hold_no_names(self):
        self.assertEqual((HERE / "results/files.csv").read_text().splitlines()[0], "sandbox_mode,approval_policy never,default_permissions,home settings,text")
        self.assertFalse(re.search(r"[/@:]", (HERE / "results/files.csv").read_text()))


if __name__ == "__main__":
    unittest.main()
