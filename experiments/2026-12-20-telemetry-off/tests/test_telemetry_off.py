"""telemetry-off: the committed tables come from vyhodnot.py on the committed runs, the evaluator counts a connection
where it opened, and the predictions are the files the locks froze.
  python3 -I -m unittest discover -s experiments/2026-12-20-telemetry-off/tests"""
import hashlib
import subprocess
import sys
import unittest
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
RESULTS = EXP / "results"


def lock(part, name):
    for line in (EXP / "harness" / part / "ZAMEK.sha256").read_text().splitlines():
        digest, path = line.split(maxsplit=1)
        if path == name:
            return digest
    raise KeyError(name)


def evaluate(*runs):
    return subprocess.run([sys.executable, "-I", str(EXP / "harness/vyhodnot.py"), *map(str, runs)],
                          capture_output=True, text=True, check=True).stdout


class TelemetryOff(unittest.TestCase):
    def test_the_predictions_are_the_locked_files(self):
        for part, path in (("a", EXP / "predictions/telemetry-a.md"), ("b", EXP / "predictions/telemetry-b.md")):
            with self.subTest(part=part):
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), lock(part, "PREDIKCE.md"))

    def test_copilots_switch_comes_from_the_locked_help_text(self):
        path = RESULTS / "copilot-help-environment.txt"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), lock("b", "zdroje/help-environment.txt"))
        self.assertIn("`COPILOT_TELEMETRY_DISABLED`: set to \"true\"", path.read_text())

    def test_the_guest_scripts_are_the_locked_ones_but_for_the_headers_colon(self):
        # the committed copies add ": it" to the Existing-tool line so that tools/existing_tool.py reads it; with that
        # undone, each is byte for byte the script that ran
        for part in ("a", "b"):
            with self.subTest(part=part):
                data = (EXP / "harness" / part / "guest-tele.sh").read_bytes()
                ran = data.replace(b"(https://osquery.io): it would inventory", b"(https://osquery.io) would inventory", 1)
                self.assertNotEqual(ran, data)
                self.assertEqual(hashlib.sha256(ran).hexdigest(), lock(part, "guest-tele.sh"))

    def test_the_table_is_the_evaluators_output_on_the_committed_runs(self):
        runs = sorted(p for p in RESULTS.iterdir() if (p / "net.jsonl").exists())
        names = [line.split(":")[0][3:] for line in (RESULTS / "telemetry-table.md").read_text().splitlines()
                 if line.startswith("## ")]
        self.assertEqual(evaluate(*(RESULTS / n for n in names)), (RESULTS / "telemetry-table.md").read_text())
        self.assertEqual(sorted(names), [p.name for p in runs])

    def test_a_connection_counts_where_it_opened(self):
        # proxy.py writes "t" when the connection opens and "s" is its length; all five of Claude Code's opened in
        # the session (they were missed while the evaluator subtracted "s")
        out = evaluate(RESULTS / "tele-claude-default")
        self.assertIn("version 2.1.353", out)
        self.assertIn("session: 5 connections, 18023 B up, 587729 B down", out)


if __name__ == "__main__":
    unittest.main()
