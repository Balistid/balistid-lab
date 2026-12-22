"""autofetch: the prediction and the scripts are the files the locks froze, every counted run and repeat booted the
pinned files and saw its controls, no connection of the tool's user went around the proxy, and the committed table and
chart are the scorer's output on the committed runs.
  python3 -I -m unittest discover -s experiments/2026-12-22-autofetch/tests"""
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fixture import E, LIB, NEW, NPM, OLD, mkrun, new

EXP = Path(__file__).resolve().parent.parent
H, RESULTS = EXP / "harness", EXP / "results"
# sha256 of harness/boot_net.py and harness/proxy.py at commit 5e796ce, the harness installed for these runs
BOOT_RAN = "dff73c3b83fad6816e72b926deb8f4283597e4538336f42b1350b83db3967ca9"
PROXY_RAN = "175f184434065210e88703b3c911e5cdd42981a49162f99635a9ae1adbafc0a9"
CELLS = [f"af-{t}-{m}" for m in ("previous", "latest") for t in ("claude", "codex", "copilot", "gemini", "opencode")]
RUNS = CELLS + ["af-claude-previous-native"] + [f"af-{r}-{c}" for r in ("r2", "r3") for c in (
    "copilot-previous", "gemini-previous", "claude-previous-native", "claude-previous")]


# the committed copies of three locked files add ": it" to their Existing-tool line, so that tools/existing_tool.py reads it
COLON = {"guest-fetch.sh": (b"osquery.io): it would", b"osquery.io) would"), "vyhodnot.py": (b"tool: jq: it can", b"tool: jq can"),
         "integrity.py": (b"verify`: it checks", b"verify` checks")}


def sha(path):
    """the sum of the file, with the colon taken out again in a locked file, so of the file that ran"""
    data = path.read_bytes()
    if path.parent == H and path.name in COLON:
        added, ran = COLON[path.name]
        assert data.count(added) == 1
        data = data.replace(added, ran)
    return hashlib.sha256(data).hexdigest()


def lock(name):
    return dict(reversed(line.split(maxsplit=1)) for line in (H / name).read_text().splitlines())


class Autofetch(unittest.TestCase):
    def test_the_prediction_and_the_locked_scripts_are_the_frozen_files(self):
        self.assertEqual(sha(EXP / "predictions/autofetch.md"), lock("ZAMEK.v1.sha256")["PREDIKCE.md"])
        for name, digest in lock("ZAMEK.sha256").items():
            with self.subTest(name=name):
                if name == "VSTUPY.sha256":   # committed with ~ for the host's home folder
                    self.assertIn(f"INPUTS_SUM={digest}", (H / "beh-net.sh").read_text())
                else:
                    self.assertEqual(digest, sha(EXP / "predictions/autofetch.md" if name == "PREDIKCE.md" else H / name))

    def test_both_start_scripts_pin_the_harness_that_ran(self):
        for name in ("beh-net.sh", "beh-rep.sh"):
            text = (H / name).read_text()
            self.assertEqual(re.findall(r"(?:BOOT|PROXY|GUEST)_SUM=([0-9a-f]{64})", text), [BOOT_RAN, PROXY_RAN, sha(H / "guest-fetch.sh")])

    def test_every_run_booted_the_pinned_files_and_saw_its_controls(self):
        sums = {Path(p).name: d for d, p in (x.split(maxsplit=1) for x in (H / "VSTUPY.sha256").read_text().splitlines())}
        for run in RUNS:
            with self.subTest(run=run):
                prov = (RESULTS / run / "provenance.txt").read_text()
                self.assertTrue(prov.startswith("accel kvm\n"))
                self.assertIn(f"gwb.sh sha256 {sha(H / 'guest-fetch.sh')}\n", prov)
                self.assertIn(f"fwd proxy.py sha256 {PROXY_RAN}\n", prov)
                self.assertNotIn("deny ", prov)
                booted = re.findall(r"^(\S+\.t(?:gz|ar\.xz)) sha256 ([0-9a-f]{64})$", prov, re.M)
                self.assertTrue(booted)
                for name, digest in booted:
                    self.assertEqual(digest, sums[name])
                o = RESULTS / run / "out/o"
                controls = [x.split() for x in (o / "net-control.txt").read_text().splitlines() if re.fullmatch(r"\S+ \d+ \d+", x)]
                self.assertEqual([c[0] for c in controls], ["127.0.0.1", "192.0.2.1", "2001:db8::1"])
                self.assertTrue(all(int(c[2]) >= 1 for c in controls))
                direct = re.findall(r" DST=(\S+) .* DPT=(\d+) ", (o / "direct.txt").read_text())
                self.assertEqual(direct, [("127.0.0.1", "9"), ("192.0.2.1", "443"), ("2001:0db8:0000:0000:0000:0000:0000:0001", "443")])

    def test_the_table_is_the_scorers_output(self):
        out = subprocess.run([sys.executable, "-I", str(H / "score/table.py")], capture_output=True, text=True, check=True).stdout
        self.assertEqual(out, (RESULTS / "table.txt").read_text())

    def test_the_chart_is_drawn_from_the_committed_runs(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, "-I", str(H / "fetch_chart.py"), "--out", str(Path(d) / "f.svg")], capture_output=True, check=True)
            self.assertEqual((Path(d) / "f.svg").read_text(), (RESULTS / "fetch.svg").read_text())


class Reduce(unittest.TestCase):
    def test_a_reduced_run_reads_as_the_raw_one(self):
        js, other = NPM + "/@google/gemini-cli/bundle/gemini.js", "/home/dev/untouched.txt"
        ev = [E(1, 20, "exec", "/usr/local/bin/node", argv="node x"), E(1.5, 20, "open", other), E(1.6, 20, "open", "/home/dev/.x"),
              E(3, 10, "exec", "/usr/local/bin/node", argv0="npm install x", argv="npm install x"), E(6.7, 10, "open", js, argv0="npm install x"),
              E(7, 11, "read", NPM + "/gone.js"), E(8, 13, "read", js), E(9, 10, "open", other + "2", argv0="npm install x"),   # pid 13: npm's child
              E(790, 12, "exec", js)]
        with tempfile.TemporaryDirectory() as d:
            raw = mkrun(d, "raw", pre=[(OLD, 5, "script", js), (LIB, 9, "-", other)], end=[(NEW, 5, "script", js), (LIB, 9, "-", other), (LIB, 3, "-", "/tmp/a")],
                        ev=ev, proc=[{"t": 1797900004, "procs": [{"pid": 10, "ppid": 1, "args": ["npm install x"], "rss": 5}]}], restart_ver="0.74.1")
            subprocess.run([sys.executable, "-I", str(H / "reduce.py"), str(raw), "-", str(H / "VSTUPY.sha256"), str(Path(d) / "red/raw")], check=True)
            red = Path(d) / "red/raw"
            self.assertNotIn(other + "\n", (red / "out/o/manifest-end.tsv").read_text())
            self.assertLess((red / "out/o/open.jsonl").stat().st_size, (raw / "out/o/open.jsonl").stat().st_size)
            a, b = new(raw), new(red)
            a.pop("dir"), b.pop("dir")
            self.assertEqual(a, b)
            self.assertIn(NPM + "/gone.js", b["gone"])
            self.assertEqual(b["files"][0]["use"]["F1_installer"], 1)


if __name__ == "__main__":
    unittest.main()
