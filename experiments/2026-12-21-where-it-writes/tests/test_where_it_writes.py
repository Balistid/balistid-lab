"""where-it-writes: the prediction is the file the locks froze, every counted run booted the pinned guest script and
inputs, and the committed table and chart are the evaluator's output on the committed runs.
  python3 -I -m unittest discover -s experiments/2026-12-21-where-it-writes/tests"""
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
H, RESULTS = EXP / "harness", EXP / "results"
CELLS = ("xdg-claude-var", "xdg-claude-xdg", "xdg-codex-var", "xdg-codex-xdg", "xdg-gemini-var-b",
         "xdg-gemini-xdg-b", "xdg-copilot-var-c", "xdg-copilot-xdg-c", "xdg-opencode-xdg-c")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guest_sum():
    """the sum of the guest script that ran: the committed copy adds ": it" to its Existing-tool line so that
    tools/existing_tool.py reads it"""
    data = (H / "guest-xdg.sh").read_bytes()
    ran = data.replace(b"(https://osquery.io): it would inventory", b"(https://osquery.io) would inventory", 1)
    assert ran != data
    return hashlib.sha256(ran).hexdigest()


def lock(name, file):
    return dict(reversed(line.split(maxsplit=1)) for line in (H / name).read_text().splitlines())[file]


def pinned(script, var):
    return re.search(rf"{var}=([0-9a-f]{{64}})", (H / script).read_text()).group(1)


class WhereItWrites(unittest.TestCase):
    def test_the_prediction_is_the_locked_file_in_both_locks(self):
        digest = sha(EXP / "predictions/where-it-writes.md")
        self.assertEqual(digest, lock("ZAMEK.v1.sha256", "PREDIKCE.md"))
        self.assertEqual(digest, lock("ZAMEK.sha256", "PREDIKCE.md"))

    def test_the_guest_script_and_boot_are_the_pinned_ones(self):
        for script in ("beh-net.sh", "beh-net-b.sh", "beh-net-c.sh"):
            with self.subTest(script=script):
                self.assertEqual(guest_sum(), pinned(script, "GUEST_SUM"))
                self.assertEqual(sha(H / "boot-xdg.py"), pinned(script, "BOOT_SUM"))

    def test_every_run_booted_the_pinned_guest_and_its_tarballs(self):
        sums = {Path(p).name: d for d, p in (l.split(maxsplit=1) for l in (H / "VSTUPY.sha256").read_text().splitlines())}
        for run in CELLS:
            with self.subTest(run=run):
                prov = (RESULTS / run / "provenance.txt").read_text()
                self.assertIn(f"gwb.sh sha256 {guest_sum()}\n", prov)
                self.assertNotIn("deny ", prov)
                booted = re.findall(r"^(\S+\.t(?:gz|ar\.xz)) sha256 ([0-9a-f]{64})$", prov, re.M)
                self.assertTrue(booted)
                for name, digest in booted:
                    self.assertEqual(digest, sums[name])

    def test_the_table_is_the_evaluators_output(self):
        out = subprocess.run([sys.executable, "-I", str(H / "vyhodnot.py"), *(str(RESULTS / r) for r in CELLS)],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, (RESULTS / "where-table.md").read_text())

    def test_the_chart_is_drawn_from_the_committed_runs(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-I", str(H / "where_chart.py"), "--runs", str(RESULTS), "--out",
                            str(Path(d) / "w.svg")], capture_output=True, check=True)
            self.assertEqual((Path(d) / "w.svg").read_text(), (RESULTS / "where.svg").read_text())

    def test_claude_config_dir_moved_claude_json_too(self):
        # the prediction said ~/.claude.json would stay in ~; it went into CLAUDE_CONFIG_DIR
        find = (RESULTS / "xdg-claude-var/out/o/snap/C/find.txt").read_text()
        self.assertIn(" /home/dev/y/claude/.claude.json\n", find)
        self.assertNotIn(" /home/dev/.claude", find)


if __name__ == "__main__":
    unittest.main()
