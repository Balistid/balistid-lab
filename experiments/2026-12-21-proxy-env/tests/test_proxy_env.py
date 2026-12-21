"""proxy-env: the prediction is the file the lock froze, every counted run booted the pinned guest script and inputs
and saw its positive control, and the committed table and chart are the evaluator's output on the committed runs.
  python3 -I -m unittest discover -s experiments/2026-12-21-proxy-env/tests"""
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
H, RESULTS = EXP / "harness", EXP / "results"
CELLS = tuple(f"prx-{t}-proxy" for t in ("claude", "codex", "gemini", "copilot", "opencode"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guest_sum():
    """the sum of the guest script that ran: the committed copy adds ": it" to its Existing-tool line so that
    tools/existing_tool.py reads it"""
    data = (H / "guest-proxy.sh").read_bytes()
    ran = data.replace(b"(https://osquery.io): it would inventory", b"(https://osquery.io) would inventory", 1)
    assert ran != data
    return hashlib.sha256(ran).hexdigest()


def lock(name, file):
    return dict(reversed(line.split(maxsplit=1)) for line in (H / name).read_text().splitlines())[file]


class ProxyEnv(unittest.TestCase):
    def test_the_prediction_is_the_locked_file(self):
        self.assertEqual(sha(EXP / "predictions/proxy-env.md"), lock("ZAMEK.sha256", "PREDIKCE.md"))
        self.assertEqual(sha(EXP / "predictions/changes.md"), lock("ZAMEK.sha256", "ZMENY.md"))
        self.assertEqual(sha(H / "vyhodnot.py"), lock("ZAMEK.sha256", "vyhodnot.py"))

    def test_the_start_script_pins_the_guest_and_boot_that_ran(self):
        text = (H / "beh-net.sh").read_text()
        self.assertEqual(guest_sum(), re.search(r"GUEST_SUM=([0-9a-f]{64})", text).group(1))
        self.assertEqual(sha(H / "boot-xdg.py"), re.search(r"BOOT_SUM=([0-9a-f]{64})", text).group(1))
        self.assertEqual(sha(H / "beh-net.sh"), lock("BEH.sha256", "beh-net.sh"))

    def test_every_run_booted_the_pinned_guest_and_its_tarballs_and_saw_its_control(self):
        sums = {Path(p).name: d for d, p in (l.split(maxsplit=1) for l in (H / "VSTUPY.sha256").read_text().splitlines())}
        for run in CELLS:
            with self.subTest(run=run):
                prov = (RESULTS / run / "provenance.txt").read_text()
                self.assertIn(f"gwb.sh sha256 {guest_sum()}\n", prov)
                self.assertIn("accel kvm\n", prov)
                self.assertNotIn("deny ", prov)
                booted = re.findall(r"^(\S+\.t(?:gz|ar\.xz)) sha256 ([0-9a-f]{64})$", prov, re.M)
                self.assertTrue(booted)
                for name, digest in booted:
                    self.assertEqual(digest, sums[name])
                self.assertGreaterEqual(int((RESULTS / run / "out/o/control.txt").read_text().split()[-1]), 1)

    def test_the_table_is_the_evaluators_output(self):
        out = subprocess.run([sys.executable, "-I", str(H / "vyhodnot.py"), *(str(RESULTS / r) for r in CELLS)],
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, (RESULTS / "proxy-table.md").read_text())

    def test_the_chart_is_drawn_from_the_committed_runs(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-I", str(H / "proxy_chart.py"), "--runs", str(RESULTS), "--out",
                            str(Path(d) / "p.svg")], capture_output=True, check=True)
            self.assertEqual((Path(d) / "p.svg").read_text(), (RESULTS / "proxy.svg").read_text())

    def test_no_run_has_a_connection_around_the_proxy(self):
        table = (RESULTS / "proxy-table.md").read_text()
        self.assertEqual(len(re.findall(r"0 direct leaving the guest, 0 direct to loopback", table)), 2 * len(CELLS))


if __name__ == "__main__":
    unittest.main()
