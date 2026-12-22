import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "harness" / "telemetrie_graf.py"
T0, T1, T2 = 1000, 1180, 4780


def make_run(root, tool, mode, net, prefix="tele", fail=False, session_end=True, net_file=True, cell=None):
    run = Path(root) / f"{prefix}-{tool}-{mode}"
    o = run / "out" / "o"
    (o / "snap" / "C").mkdir(parents=True)
    (o / "cell.txt").write_text(cell or f"{tool} {mode} 3600\n")
    (o / "session-start.txt").write_text(f"{T0}\n")
    if session_end:
        (o / "session-end.txt").write_text(f"{T1}\n")
    (o / "snap" / "C" / "t.txt").write_text(f"{T2}\n")
    (o / "proc.jsonl").write_text(json.dumps({"t": T0, "procs": []}) + "\n")
    if fail:
        (o / "FAIL.txt").write_text("boom\n")
    if net_file:
        (run / "net.jsonl").write_text("".join(json.dumps(r) + "\n" for r in net))
    return run


def conn(t, name, up, down=0, s=5.0):
    return {"t": t, "name": name, "outcome": "closed", "up": up, "down": down, "s": s}


def run_script(root, out):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), "--runs", str(root), "--out", str(out)],
                          capture_output=True, text=True)


class Graf(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "runs"
        self.root.mkdir()
        self.out = Path(self.tmp.name) / "g.svg"

    def tearDown(self):
        self.tmp.cleanup()

    def test_windows_follow_the_open_time_not_the_close_time(self):
        net = [conn(T0 - 100, "setup.example", 7),                  # install, before the session
               conn(T0 + 5, "long.example", 100, 1, s=170.0),       # opened in the session, closed with it
               conn(T1 + 10, "idle.example", 30, 2),
               conn(T2, "after.example", 9),                         # at snapshot C: outside
               {"t": T0 + 6, "outcome": "closed", "up": 5000}]       # no name: not counted
        make_run(self.root, "claude", "default", net)
        r = run_script(self.root, self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = {tuple(l.split()[:3]): l.split() for l in r.stdout.splitlines() if l.startswith("claude")}
        self.assertEqual(rows[("claude", "default", "session")][4:7], ["1", "100", "1"])
        self.assertEqual(rows[("claude", "default", "idle")][4:7], ["1", "30", "2"])

    def test_top_hosts_then_other_and_not_run_yet(self):
        net = [conn(T0 + 1, f"h{i}.example", 100 * (i + 1)) for i in range(6)]
        make_run(self.root, "codex", "off", net)
        r = run_script(self.root, self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        line = next(l for l in r.stdout.splitlines() if l.startswith("codex") and "session" in l)
        self.assertIn("h5.example (1, 600)", line)
        self.assertIn("other (3 hosts) (3, 600)", line)
        svg = self.out.read_text()
        self.assertIn("not run yet", svg)
        self.assertNotRegex(svg, r'<rect x="0"|<rect[^>]*width="(100%|720)')   # no full-bleed background
        self.assertEqual(svg.count('fill="#ffffff"'), 1)   # one white card; every other rect is a bar or a legend mark

    def test_codex_switch_independent_traffic_is_categorised_for_codex_only(self):
        def net():
            return [conn(T0 + 5, "api.github.com", 5, s=1.5),           # before codeload: update check
                    conn(T0 + 6, "api.github.com", 6, s=1.2),           # touches codeload for 0.2 s of its 10 s: update check
                    conn(T0 + 8, "api.github.com", 10, s=9.0),          # covers most of codeload: plugin sync
                    conn(T0 + 7, "codeload.github.com", 20, s=10.0),
                    conn(T0 + 9, "files.openai.com", 50), conn(T0 + 60, "chatgpt.com", 40),
                    conn(T0 + 6, "registry.npmjs.org", 7), conn(T0 + 6, "raw.githubusercontent.com", 3),
                    conn(T0 + 63, "ab.chatgpt.com", 90)]
        make_run(self.root, "codex", "default", net())
        make_run(self.root, "claude", "default", net())
        r = run_script(self.root, self.out)
        codex = next(l for l in r.stdout.splitlines() if l.startswith("codex") and "session" in l)
        self.assertIn("ab.chatgpt.com (1, 90); plugin sync† (4, 120); update check‡ (3, 18); announcement tip§ (1, 3)", codex)
        self.assertIn("[† = api.github.com x1, chatgpt.com x1, codeload.github.com x1, files.openai.com x1]", codex)
        self.assertIn("[‡ = api.github.com x2, registry.npmjs.org x1]", codex)
        claude = next(l for l in r.stdout.splitlines() if l.startswith("claude") and "session" in l)
        self.assertNotRegex(claude, "[†‡§]")
        svg = self.out.read_text()
        self.assertIn("inferred from connection timing", svg)

    def test_npm_registry_is_labelled_per_mode_for_opencode_and_update_check_for_gemini(self):
        make_run(self.root, "opencode", "default", [conn(T0 + 2, "registry.npmjs.org", 40), conn(T0 + 3, "models.opencode.ai", 10)],
                 prefix="tele-b")
        make_run(self.root, "opencode", "off", [conn(T0 + 2, "registry.npmjs.org", 40)], prefix="tele-b")
        make_run(self.root, "gemini", "default", [conn(T0 + 2, "registry.npmjs.org", 40)])
        make_run(self.root, "gemini", "off", [conn(T0 + 2, "registry.npmjs.org", 40)])
        r = run_script(self.root, self.out)
        rows = [l for l in r.stdout.splitlines() if "session" in l]
        opencode = [l for l in rows if l.startswith("opencode")]
        self.assertIn("models.opencode.ai (1, 10); npm: plugin install + update check¶ (1, 40)  [¶ = registry.npmjs.org x1]", opencode[0])
        self.assertIn("npm: plugin install¶ (1, 40)", opencode[1])
        self.assertNotIn("update check", opencode[1])
        gemini = [l for l in rows if l.startswith("gemini")]
        self.assertEqual(len(gemini), 2)
        for l in gemini:
            self.assertIn("update check‡ (1, 40)  [‡ = registry.npmjs.org x1]", l)
            self.assertNotIn("¶", l)
        svg = self.out.read_text()
        text = re.sub(r"</text>\s*<text[^>]*>", " ", svg)
        for phrase in ("Rules read from opencode v1.19.6 and Gemini CLI v0.74.1;", "the split is inferred from the off run",
                       "Each tool started and left at its first screen for 180 s, no login, one run per cell.",
                       "opencode has no telemetry switch (its switches are DISABLE_AUTOUPDATE and DISABLE_MODELS_FETCH)"):
            self.assertIn(phrase, text)
        self.assertIn("update check (Gemini CLI): registry.npmjs.org", svg)
        self.assertIn("Across 2 tools, the telemetry switch removed 1 of the 1 hosts", svg.split("<title>")[1].split("</title>")[0])

    def test_codex_categories_stay_out_of_the_title_counts(self):
        net_default = [conn(T0 + 1, "ab.chatgpt.com", 1), conn(T0 + 2, "codeload.github.com", 1), conn(T0 + 3, "registry.npmjs.org", 1)]
        make_run(self.root, "codex", "default", net_default)
        make_run(self.root, "codex", "off", [conn(T0 + 2, "registry.npmjs.org", 1)])
        run_script(self.root, self.out)
        self.assertIn("removed 1 of the 1 hosts", self.out.read_text())

    def test_idle_column_only_when_something_opened_in_it(self):
        make_run(self.root, "claude", "default", [conn(T0 + 5, "a.example", 10)])
        r = run_script(self.root, self.out)
        svg = self.out.read_text()
        self.assertNotIn("idle watch,", svg)
        self.assertIn("No tool opened a connection in the 3600 s after the session (1 of 1 finished runs).", svg)
        make_run(self.root, "claude", "off", [conn(T1 + 5, "a.example", 10)])
        run_script(self.root, self.out)
        svg = self.out.read_text()
        self.assertIn("idle watch, 3600 s", svg)
        self.assertIn("1 of 2 finished runs opened a connection", svg)

    def test_title_counts_hosts_removed_and_added_with_both_runs_only(self):
        make_run(self.root, "claude", "default", [conn(T0 + 1, "a.example", 1), conn(T0 + 2, "b.example", 1)])
        make_run(self.root, "claude", "off", [conn(T0 + 1, "a.example", 1), conn(T0 + 2, "c.example", 1)])
        make_run(self.root, "codex", "default", [conn(T0 + 1, "x.example", 1)])
        run_script(self.root, self.out)
        self.assertIn("Across 1 tools, the telemetry switch removed 1 of the 2 hosts outside the marked start-up categories; "
                      "1 new host appeared.", self.out.read_text())

    def test_both_prefixes_are_found(self):
        make_run(self.root, "copilot", "default", [conn(T0 + 1, "a.example", 10)], prefix="tele-b")
        r = run_script(self.root, self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("a.example (1, 10)", r.stdout)

    def test_run_still_going_is_not_run_yet(self):
        (self.root / "tele-claude-off").mkdir()
        r = run_script(self.root, self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("claude    off      not run yet", r.stdout)

    def test_fail_closed(self):
        cases = {"FAIL.txt": dict(fail=True), "no session-end": dict(session_end=False),
                 "no proxy log": dict(net_file=False), "wrong cell": dict(cell="gemini off 3600\n")}
        for label, kw in cases.items():
            with self.subTest(label):
                make_run(self.root, "claude", "default", [], **kw)
                r = run_script(self.root, self.out)
                self.assertNotEqual(r.returncode, 0)
                self.assertFalse(self.out.exists())
                shutil.rmtree(self.root / "tele-claude-default")


if __name__ == "__main__":
    unittest.main()
