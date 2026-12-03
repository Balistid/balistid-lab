"""The prose caps: each capped file's committed blob stays within its line cap and lines * 120 bytes."""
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
import docs_budget  # noqa: E402

CAPS = {"README.md": 120, "LIMITS.md": 160, "SECURITY.md": 60, "ENGINEERING.md": 160, "RESEARCH.md": 250,
        "adr/0001-x.md": 200, "experiments/2026-01-01-x/README.md": 250, "docs/claims-audit.md": 500,
        "docs/notes.md": 200, ".github/pull_request_template.md": 40}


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
class Budget(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        git(self.repo, "init", "-q")

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_capped_path_that_is_a_symlink_fails(self):
        commit(self.repo, {"long.txt": "x\n" * 500})
        Path(self.repo, "README.md").symlink_to("long.txt")
        commit(self.repo, {})
        self.assertEqual(docs_budget.check(Path(self.repo)), ["README.md: a symlink, not a file"])

    def test_every_file_at_its_caps_passes(self):
        commit(self.repo, {name: ("x" * 119 + "\n") * cap for name, cap in CAPS.items()})
        self.assertEqual(docs_budget.check(Path(self.repo)), [])

    def test_one_line_over_the_cap_fails(self):
        for name, cap in CAPS.items():
            with self.subTest(name=name):
                commit(self.repo, {n: "x\n" * c for n, c in CAPS.items()} | {name: "x\n" * cap + "x"})
                self.assertEqual(docs_budget.check(Path(self.repo)), [f"{name}: {cap + 1} lines > cap {cap}"])

    def test_bytes_over_lines_times_120_fail(self):
        for name, cap in CAPS.items():
            with self.subTest(name=name):
                commit(self.repo, {n: "x\n" * c for n, c in CAPS.items()} | {name: "x" * (cap * 120 + 1)})
                self.assertEqual(docs_budget.check(Path(self.repo)),
                                 [f"{name}: {cap * 120 + 1} bytes > cap {cap * 120}"])

    def test_missing_files_and_uncapped_paths_pass(self):
        long = "x\n" * 1000
        commit(self.repo, {"notes.md": long, "adr/old/README.md": long, "experiments/x/notes.md": long,
                           "experiments/x/results/README.md": long, "docs/brand/README.md": long,
                           "tools/README.md": long})
        self.assertEqual(docs_budget.check(Path(self.repo)), [])

    def test_the_committed_blob_counts_not_the_working_file(self):
        commit(self.repo, {"README.md": "x\n"})
        Path(self.repo, "README.md").write_text("x\n" * 500)
        git(self.repo, "add", "README.md")
        self.assertEqual(docs_budget.check(Path(self.repo)), [])
        git(self.repo, "commit", "-q", "-m", "t")
        self.assertEqual(docs_budget.check(Path(self.repo)), ["README.md: 500 lines > cap 120"])

    def test_a_range_names_each_commit_over_a_cap(self):
        base = commit(self.repo, {"README.md": "x\n"})
        over = commit(self.repo, {"SECURITY.md": "x\n" * 61})
        commit(self.repo, {"SECURITY.md": "x\n"})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(docs_budget.main([], repo=Path(self.repo)), 0)
            self.assertEqual(docs_budget.main(["--range", f"{base}..HEAD"], repo=Path(self.repo)), 1)
        self.assertEqual(out.getvalue(), f"docs-budget: {over[:12]}: SECURITY.md: 61 lines > cap 60\n")


if __name__ == "__main__":
    unittest.main()
