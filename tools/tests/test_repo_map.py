"""The README's repository map names every tracked top-level entry, and only tracked paths."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import repo_map  # noqa: E402

TREE = ("LICENSE", ".gitignore", ".gitattributes", "LIMITS.md", "tools/recompute.py", "tools/tests/test_x.py",
        ".github/CODEOWNERS", "experiments/e1/README.md")


def readme(*rows, before="", after=""):
    table = "\n".join(f"| `{r}` | something |" for r in rows)
    return (f"# Lab\n\n{before}<details><summary><b>Repository map</b></summary>\n\n| path | contents |\n|---|---|\n"
            f"{table}\n\n</details>\n{after}")


MAPPED = ("LIMITS.md", "tools/", ".github/", "experiments/")


def git(repo, *args):
    env = {"PATH": os.environ["PATH"], "HOME": repo, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(["git", "-C", repo, *args], env=env, check=True, capture_output=True, text=True).stdout


@unittest.skipUnless(shutil.which("git"), "git is needed")
class RepoMap(unittest.TestCase):
    def problems(self, text, tree=TREE):
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "init", "-q")
            for name in tree:
                Path(tmp, name).parent.mkdir(parents=True, exist_ok=True)
                Path(tmp, name).write_text("x\n")
            if text is not None:
                Path(tmp, "README.md").write_text(text)
            git(tmp, "add", "-A")
            return repo_map.check(Path(tmp))

    def test_a_map_naming_every_top_level_entry_passes(self):
        self.assertEqual(self.problems(readme(*MAPPED)), [])
        self.assertEqual(self.problems(readme(*MAPPED, "tools/recompute.py", "experiments/e1/")), [])

    def test_an_unnamed_top_level_directory_or_file_fails(self):
        self.assertEqual(self.problems(readme("LIMITS.md", ".github/", "experiments/")),
                         ["README.md: the repository map has no row for `tools/`"])
        self.assertEqual(self.problems(readme(*MAPPED[1:])),
                         ["README.md: the repository map has no row for `LIMITS.md`"])

    def test_the_ignore_list_needs_no_row_and_nothing_else_is_ignored(self):
        self.assertEqual(self.problems(readme(*MAPPED), tree=TREE + ("SECURITY.md",)),
                         ["README.md: the repository map has no row for `SECURITY.md`"])

    def test_a_row_naming_an_untracked_path_fails(self):
        for row in ("RESEARCH.md", "adr/", "tools/missing.py", "tools", "experiments/y/", "tools/tests"):
            with self.subTest(row=row):
                self.assertEqual(self.problems(readme(*MAPPED, row)),
                                 [f"README.md: the repository map names `{row}`, which git does not track"])

    def test_a_table_outside_the_map_block_does_not_count(self):
        elsewhere = "| `tools/` | outside |\n\n"
        self.assertNotEqual(self.problems(readme("LIMITS.md", ".github/", "experiments/", before=elsewhere)), [])
        self.assertNotEqual(self.problems(readme("LIMITS.md", ".github/", "experiments/", after=elsewhere)), [])

    def test_a_readme_without_the_map_fails(self):
        self.assertEqual(self.problems("# Lab\n\n| `tools/` | x |\n"), ["README.md: no <details> Repository map block"])
        self.assertEqual(self.problems(None), ["README.md: not tracked"])


if __name__ == "__main__":
    unittest.main()
