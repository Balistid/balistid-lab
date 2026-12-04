"""Rule 3 over the history: .gitleaks.toml finds host data and lets the guest's own paths through."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
U = "jvc" + "0n"   # assembled so this file does not match itself
H = "/ho" + "me/"


def scan(files):
    """{relative path: [rule ids]} gitleaks reports for these files, laid out like the repository"""
    with tempfile.TemporaryDirectory() as d:
        for name, text in files.items():
            Path(d, name).parent.mkdir(parents=True, exist_ok=True)
            Path(d, name).write_text(text)
        rep = Path(d, "report.json")
        subprocess.run(["gitleaks", "dir", "--config", str(REPO / ".gitleaks.toml"), "--no-banner", "--exit-code", "0",
                        "--report-format", "json", "--report-path", str(rep), "."], check=True, capture_output=True,
                       cwd=d)   # "." keeps the paths relative, as the allowlists' paths are
        out = {}
        for f in json.loads(rep.read_text() or "[]"):
            out.setdefault(os.path.relpath(f["File"], d) if os.path.isabs(f["File"]) else f["File"], []).append(f["RuleID"])
        return out


@unittest.skipUnless(shutil.which("gitleaks") or os.environ.get("CI"), "gitleaks is needed (CI installs a pinned one)")
class Config(unittest.TestCase):
    def setUp(self):
        self.assertTrue(shutil.which("gitleaks"), "CI must install gitleaks before the tests")

    def test_host_data_is_found(self):
        found = scan({"a.txt": f"cwd {H}{U}/Projects\n", "b.txt": f"git user {U}\n", "g.txt": f"{H}alice/notes\n"})
        self.assertEqual(set(found), {"a.txt", "b.txt", "g.txt"})
        self.assertIn("maintainer-user", found["b.txt"])
        self.assertIn("host-home-path", found["g.txt"])

    def test_the_public_handle_is_not_the_account_name(self):
        self.assertEqual(scan({"CODEOWNERS": "* @" + U.capitalize() + "\n"}), {})

    def test_the_guest_home_passes_anywhere(self):
        self.assertEqual(scan({"d.txt": f"cwd {H}dev/work/app\n", "e.md": f"the guest's home is {H}dev.\n"}), {})

    def test_a_guest_lookup_passes_only_inside_a_run_s_observations(self):
        run = "experiments/2026-01-01-x/results/2026-01-02-r/r1-out/zdi/cc/A.audit"
        line = f'type=PATH msg=audit(1.0:1): item=0 name="{H}CLAUDE.md" nametype=UNKNOWN\n'
        self.assertEqual(scan({run: line}), {})
        self.assertEqual(set(scan({"docs/notes.md": line})), {"docs/notes.md"})

    def test_a_throwaway_home_passes_only_in_the_fake_api_s_host_tests(self):
        line = f'mkdir -p "$D{H}work/app"\n'
        self.assertEqual(scan({"experiments/2026-11-29-sandbox-walls/harness/tools/mockapi/hosttest.sh": line}), {})
        self.assertEqual(set(scan({"tools/other.sh": line})), {"tools/other.sh"})

    def test_a_window_s_content_key_passes_only_in_a_rule_pairs_window(self):
        line = '  "content_key": "' + "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb" + '",\n'
        window = "experiments/2026-11-27-rule-pairs/data/windows/w1/result.json"
        self.assertEqual(scan({window: line}), {})
        self.assertEqual(set(scan({"experiments/2026-01-01-x/results/r.json": line})), {"experiments/2026-01-01-x/results/r.json"})

    def test_the_archive_key_fingerprint_passes_only_in_the_image_build(self):
        line = "KEY_FPR=" + "31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE" + "\n"
        build = "experiments/2026-11-29-sandbox-walls/harness/repro/build.sh"
        self.assertEqual(scan({build: line}), {})
        self.assertEqual(set(scan({"tools/other.sh": line})), {"tools/other.sh"})

    def test_the_cut_guest_home_passes_only_in_host_data_and_its_tests(self):
        line = 'CUT = "' + H + 'de"\n'
        self.assertEqual(scan({"tools/host_data.py": line, "tools/tests/test_host_data.py": line}), {})
        self.assertEqual(set(scan({"tools/other.py": line})), {"tools/other.py"})


if __name__ == "__main__":
    unittest.main()
