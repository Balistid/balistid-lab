"""The prose caps: each capped file's committed blob stays within its line cap and lines * 120 bytes; the word caps of
the front page and of an experiment's In-short section."""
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

CAPS = {"README.md": 120, "LIMITS.md": 160, "SECURITY.md": 60, "ENGINEERING.md": 160, "RESEARCH.md": 400,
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
        Path(self.repo, "README.md").write_text("\n" * 500)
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


def words(n):
    return " ".join(["word"] * n)


FRONT_PAGE_SKIPPED = (
    '<div align="center">\n\n<h1><picture><img src="b.svg" alt="' + words(50) + '"></picture></h1>\n\n'
    "[![CI](https://example.invalid/ci.svg)](https://example.invalid) ![Platform](https://example.invalid/p.svg)\n\n"
    "</div>\n\n| a | b |\n|---|---|\n| " + words(50) + " | x |\n\n```\n" + words(50) + "\n```\n\n"
    "<details><summary>Map</summary>\n\n" + words(50) + "\n\n</details>\n\n")


def experiment(short=250, between="", head="## In short", svg="results/c.svg", after="## Method\n\nmore\n"):
    return f"# x: y\n\n{between}{head}\n{words(short)}\n\n![chart]({svg})\n\n{after}"


@unittest.skipUnless(shutil.which("git"), "git is needed")
class WordCaps(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = self.tmp.name
        git(self.repo, "init", "-q")

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self, files):
        commit(self.repo, files)
        return docs_budget.check(Path(self.repo))

    def test_the_front_page_at_400_words_passes_whatever_tables_code_html_and_details_hold(self):
        self.assertEqual(self.problems({"README.md": FRONT_PAGE_SKIPPED + words(400) + "\n"}), [])

    def test_the_front_page_at_401_words_fails(self):
        self.assertEqual(self.problems({"README.md": FRONT_PAGE_SKIPPED + words(401) + "\n"}),
                         ["README.md: 401 words of prose > cap 400"])

    def test_link_text_counts_and_the_link_target_does_not(self):
        text = f"[{words(400)}](https://example.invalid/a/long/target/with/many/parts)\n"
        self.assertEqual(self.problems({"README.md": text}), [])
        self.assertEqual(self.problems({"README.md": text + "one\n"}), ["README.md: 401 words of prose > cap 400"])

    def test_an_unclosed_fence_or_details_hides_nothing(self):
        for hidden in ("```\n", "<details>\n"):
            with self.subTest(hidden=hidden):
                self.assertEqual(self.problems({"README.md": hidden + words(401) + "\n"}),
                                 ["README.md: 401 words of prose > cap 400"])

    def test_an_experiment_with_in_short_of_250_words_and_a_chart_passes(self):
        self.assertEqual(self.problems({"experiments/2026-12-19-x/README.md": experiment(),
                                        "experiments/2026-12-19-x/results/c.svg": "<svg/>\n"}), [])

    def test_in_short_ignores_tables_html_and_the_chart_but_not_its_prose(self):
        short = ("| a | b |\n|---|---|\n| " + words(300) + " | x |\n\n<img src=\"results/c.svg\" alt=\"" + words(300) + "\">\n")
        files = {"experiments/2026-12-19-x/results/c.svg": "<svg/>\n"}
        self.assertEqual(self.problems(files | {"experiments/2026-12-19-x/README.md": experiment(250) + short}), [])
        self.assertEqual(self.problems(files | {"experiments/2026-12-19-x/README.md": experiment(251)}),
                         ["experiments/2026-12-19-x/README.md: In short is 251 words > cap 250"])

    def test_in_short_must_be_the_first_h2_right_under_the_h1(self):
        files = {"experiments/2026-12-19-x/results/c.svg": "<svg/>\n"}
        message = ['experiments/2026-12-19-x/README.md: "## In short" must come right after the H1']
        for name, text in {"missing": experiment(head="## Summary"),
                           "after prose": experiment(between="A line first.\n\n"),
                           "after another h2": experiment(between="## Why\n\ntext\n\n"),
                           "as an h3": experiment(head="### In short"),
                           "inside a fence": experiment(between="```\n## In short\n```\n\n", head="## Summary")}.items():
            with self.subTest(name=name):
                self.assertEqual(self.problems(files | {"experiments/2026-12-19-x/README.md": text}), message)

    def test_an_experiment_needs_an_svg_that_is_in_the_tree(self):
        path = "experiments/2026-12-19-x/README.md"
        message = [f"{path}: no .svg of the tree is referenced"]
        self.assertEqual(self.problems({path: experiment(svg="results/c.png")}), message)
        self.assertEqual(self.problems({path: experiment()}), message)
        self.assertEqual(self.problems({path: experiment(svg="https://example.invalid/c.svg")}), message)
        self.assertEqual(self.problems({path: experiment(), "experiments/2026-12-19-x/results/c.svg": "<svg/>\n"}), [])

    def test_experiments_before_2026_12_19_are_exempt(self):
        self.assertEqual(self.problems({"experiments/2026-12-18-x/README.md": "# x\n\n" + words(900) + "\n"}), [])
        self.assertEqual(self.problems({"experiments/2026-12-19-x/README.md": "# x\n\n" + words(900) + "\n"}),
                         ['experiments/2026-12-19-x/README.md: "## In short" must come right after the H1',
                          "experiments/2026-12-19-x/README.md: no .svg of the tree is referenced"])

    def test_the_real_tree_passes(self):
        self.assertEqual(docs_budget.check(docs_budget.REPO), [])


if __name__ == "__main__":
    unittest.main()
