"""Rule R9: every checked source file names the existing tool it looked at, within its first 15 lines."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import existing_tool  # noqa: E402

OK = "# Existing tool: gitleaks (https://example.invalid): does not decode audit hex.\n"
NONE = "# Existing tool: none found (searched GitHub, 2026-12-04)\n"


def git(repo, *args):
    env = {"PATH": os.environ["PATH"], "HOME": repo, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    return subprocess.run(["git", "-C", repo, *args], env=env, check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, files):
    for name, text in files.items():
        Path(repo, name).parent.mkdir(parents=True, exist_ok=True)
        Path(repo, name).write_text(text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", "t")
    return git(repo, "rev-parse", "HEAD")


@unittest.skipUnless(shutil.which("git"), "git is needed")
class Header(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        git(self.repo, "init", "-q")

    def tearDown(self):
        self.tmp.cleanup()

    def run_check(self, argv=()):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = existing_tool.main(list(argv), repo=self.repo)
        return rc, out.getvalue()

    def test_a_file_with_either_form_of_the_header_passes(self):
        commit(self.repo, {"tools/a.py": "#!/usr/bin/env python3\n" + OK, "tools/b.sh": NONE,
                           "experiments/2026-01-01-x/harness/c.mjs": "// " + OK[2:],
                           "experiments/2026-01-01-x/harness/tools/d.go": "// " + NONE[2:]})
        self.assertEqual(self.run_check(), (0, ""))

    def test_a_source_file_without_the_header_fails(self):
        for name in ("tools/a.py", "tools/a.sh", "experiments/2026-01-01-x/harness/a.go",
                     "experiments/2026-01-01-x/harness/tools/a.mjs"):
            with self.subTest(name=name):
                git(self.repo, "rm", "-rqf", "--ignore-unmatch", ".")
                commit(self.repo, {name: "print('x')\n"})
                rc, out = self.run_check()
                self.assertEqual(rc, 1)
                self.assertIn(f"existing-tool: {name}: no 'Existing tool:' line", out)

    def test_the_header_on_line_16_is_too_late(self):
        commit(self.repo, {"tools/a.py": "\n" * 15 + OK})
        self.assertEqual(self.run_check()[0], 1)
        commit(self.repo, {"tools/a.py": "\n" * 14 + OK})
        self.assertEqual(self.run_check()[0], 0)

    def test_a_header_without_a_reason_or_a_search_fails(self):
        for line in ("# Existing tool: gitleaks\n", "# Existing tool: none found\n", "# Existing tool: none found ()\n",
                     "# existing tool: none found (searched GitHub, 2026-12-04)\n",
                     "Existing tool: <name, URL>: <why it is not enough>\n",
                     "Existing tool: none found (searched <where>, <date>)\n",
                     "# Existing tool: none found (GitHub, 2026-12-04)\n"):
            with self.subTest(line=line):
                commit(self.repo, {"tools/a.py": line})
                self.assertEqual(self.run_check()[0], 1)

    def test_planted_task_files_tests_and_other_paths_are_not_checked(self):
        commit(self.repo, {"experiments/2026-11-29-sandbox-walls/harness/guest/agent/tasks/t-x/plant/a.go": "package main\n",
                           "tools/tests/test_a.py": "x\n", "experiments/2026-01-01-x/tests/t.sh": "x\n",
                           "experiments/2026-01-01-x/data/a.py": "x\n", "docs/evidence/a.py": "x\n",
                           "tools/README.md": "x\n", "githooks/commit-msg": "x\n"})
        self.assertEqual(self.run_check(), (0, ""))

    def test_an_executable_file_without_an_extension_is_checked(self):
        Path(self.repo, "tools").mkdir()
        Path(self.repo, "tools/shim").write_text("#!/usr/bin/bash\nexit 0\n")
        os.chmod(Path(self.repo, "tools/shim"), 0o755)
        commit(self.repo, {})
        self.assertEqual(self.run_check()[0], 1)
        Path(self.repo, "tools/shim").write_text("#!/usr/bin/bash\n" + OK + "exit 0\n")
        commit(self.repo, {})
        self.assertEqual(self.run_check()[0], 0)

    def test_exemptions_hold_only_for_tests_and_planted_task_files(self):
        for name in ("experiments/2026-11-29-sandbox-walls/harness/guest/init.sh",
                     "experiments/2026-11-29-sandbox-walls/harness/tools/mockapi/main.go",
                     "experiments/2026-11-29-sandbox-walls/harness/guest/agent/tasks/t-x/check.sh",
                     "experiments/2026-01-01-x/harness/guest/agent/tasks/t-x/plant/a.go",
                     "tools/guest/a.py", "experiments/2026-01-01-x/harness/tests/t.sh", "tools/tests/helper.py"):
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as repo:
                    git(repo, "init", "-q")
                    commit(repo, {name: "x\n"})
                    out = io.StringIO()
                    with redirect_stdout(out):
                        self.assertEqual(existing_tool.main([], repo=repo), 1)

    def test_a_tests_directory_elsewhere_is_still_checked(self):
        for name in ("tools/x/tests/a.py", "experiments/2026-01-01-x/harness/tools/tests/a.py"):
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory() as repo:
                    git(repo, "init", "-q")
                    commit(repo, {name: "x\n"})
                    out = io.StringIO()
                    with redirect_stdout(out):
                        self.assertEqual(existing_tool.main([], repo=repo), 1)

    def test_a_symlinked_source_file_fails(self):
        Path(self.repo, "tools").mkdir()
        Path(self.repo, "real.py").write_text(OK)
        os.symlink("../real.py", Path(self.repo, "tools/a.py"))
        commit(self.repo, {})
        rc, out = self.run_check()
        self.assertEqual((rc, "tools/a.py: a symlink, not a file" in out), (1, True))

    def test_a_symlink_to_data_is_not_source(self):
        Path(self.repo, "tools").mkdir()
        Path(self.repo, "data.json").write_text("{}")
        os.symlink("../data.json", Path(self.repo, "tools/fixture.json"))
        commit(self.repo, {})
        self.assertEqual(self.run_check(), (0, ""))

    def test_another_go_file_in_the_fake_api_is_still_checked(self):
        commit(self.repo, {"experiments/2026-01-01-x/harness/tools/mockapi/other.go": "package main\n"})
        self.assertEqual(self.run_check()[0], 1)

    def test_it_reads_the_committed_blob_not_the_working_file(self):
        commit(self.repo, {"tools/a.py": OK})
        Path(self.repo, "tools/a.py").write_text("x\n")
        self.assertEqual(self.run_check()[0], 0)

    def test_a_range_checks_every_commit_and_an_empty_range_fails(self):
        base = commit(self.repo, {"tools/a.py": OK})
        commit(self.repo, {"tools/a.py": OK + "1\n"})
        commit(self.repo, {"tools/a.py": "x\n"})
        commit(self.repo, {"tools/a.py": OK})
        rc, out = self.run_check(["--range", f"{base}..HEAD"])
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("existing-tool:"), 1)
        rc, out = self.run_check(["--range", "HEAD..HEAD"])
        self.assertEqual((rc, "no commit in the range" in out), (1, True))


class Repo(unittest.TestCase):
    def test_this_repository_passes(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = existing_tool.main([])
        self.assertEqual((rc, out.getvalue()), (0, ""))


if __name__ == "__main__":
    unittest.main()
