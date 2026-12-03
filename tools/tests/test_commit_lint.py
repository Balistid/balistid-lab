"""The commit lint: a Conventional Commits subject, a blank second line, one Agent trailer last, no attribution."""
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
import commit_lint  # noqa: E402

CLEAN = "docs(m7f): the README names the guards\n\nOne paragraph of why.\n\nAgent: claude/opus-5.5"
MAINTAINER = "Agent: " + "jvc" + "0n"


def body(*lines):
    return "\n".join(("fix: a subject", "", "Why it changed.") + lines)


def git(repo, *args, message=None):
    env = {"PATH": os.environ["PATH"], "HOME": repo, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    extra = ["-m", message] if message is not None else []
    return subprocess.run(["git", "-C", repo, *args, *extra], env=env, check=True,
                          capture_output=True, text=True).stdout.strip()


class Lint(unittest.TestCase):
    def test_a_clean_message_passes(self):
        self.assertEqual(commit_lint.lint(CLEAN), [])
        self.assertEqual(commit_lint.lint(CLEAN.replace("Agent: claude/opus-5.5", MAINTAINER)), [])
        self.assertEqual(commit_lint.lint(CLEAN.replace("claude/opus-5.5", "codex/gpt-6.2-sol")), [])

    def test_every_attribution_pattern_fails_in_any_case(self):
        for line in ("Co-Authored-By: Claude <noreply@example.invalid>", "co-authored-by: someone",
                     "Generated with Claude Code", "GENERATED WITH a tool", "\U0001F916 made by a robot",
                     "Claude-Session: abc123", "claude-session: abc123",
                     "https://claude.ai/code/session_1", "see CLAUDE.AI/CODE"):
            with self.subTest(line=line):
                errors = commit_lint.lint(body(line, "", "Agent: claude/opus-5.5"))
                self.assertEqual(len(errors), 1, errors)
                self.assertIn("line 4", errors[0])

    def test_a_missing_agent_line_fails(self):
        self.assertNotEqual(commit_lint.lint(body()), [])

    def test_two_agent_lines_fail(self):
        self.assertNotEqual(commit_lint.lint(body("Agent: claude/opus-5.5", "Agent: claude/opus-5.5")), [])
        self.assertNotEqual(commit_lint.lint(body("agent: someone", "", "Agent: claude/opus-5.5")), [])

    def test_an_agent_line_that_is_not_last_fails(self):
        self.assertNotEqual(commit_lint.lint(body("Agent: claude/opus-5.5", "", "Signed-off-by: t")), [])
        self.assertEqual(commit_lint.lint(body("Agent: claude/opus-5.5", "", "")), [])

    def test_a_malformed_agent_line_fails(self):
        for line in ("Agent: gpt/x", "Agent: claude/Opus", "Agent: claude/opus-5.5 ", "Agent:claude/opus-5.5",
                     "Agent: alex"):
            with self.subTest(line=line):
                self.assertNotEqual(commit_lint.lint(body(line)), [])

    def test_a_subject_over_72_characters_fails(self):
        subject = "fix: " + "x" * 67
        self.assertEqual(len(subject), 72)
        self.assertEqual(commit_lint.lint(CLEAN.replace(CLEAN.split("\n")[0], subject)), [])
        self.assertNotEqual(commit_lint.lint(CLEAN.replace(CLEAN.split("\n")[0], subject + "x")), [])

    def test_a_subject_outside_conventional_commits_fails(self):
        for subject in ("feature: a thing", "Docs: a thing", "docs a thing", "docs(M7): a thing", "docs:  "):
            with self.subTest(subject=subject):
                self.assertNotEqual(commit_lint.lint(CLEAN.replace(CLEAN.split("\n")[0], subject)), [])
        for kind in commit_lint.TYPES.split("|"):
            self.assertEqual(commit_lint.lint(CLEAN.replace("docs(m7f)", kind)), [], kind)

    def test_a_second_line_that_is_not_blank_fails(self):
        self.assertNotEqual(commit_lint.lint(CLEAN.replace("guards\n\n", "guards\nmore\n")), [])

    def test_an_empty_message_fails(self):
        self.assertNotEqual(commit_lint.lint(""), [])


class MessageFile(unittest.TestCase):
    def run_file(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "COMMIT_EDITMSG")
            path.write_text(text)
            out = io.StringIO()
            with redirect_stdout(out):
                code = commit_lint.main(["--message-file", str(path)])
            return code, out.getvalue()

    def test_comment_lines_are_ignored(self):
        text = CLEAN + "\n# Please enter the commit message.\n# Co-Authored-By: in a comment\n#\n"
        self.assertEqual(self.run_file(text), (0, ""))

    def test_git_own_merge_fixup_and_squash_messages_pass_the_hook(self):
        for text in ("Merge branch 'side'\n", "Merge remote-tracking branch 'origin/main'\n",
                     "fixup! fix: a subject\n", "squash! docs: x\n", "amend! fix: y\n"):
            with self.subTest(text=text):
                self.assertEqual(self.run_file(text), (0, ""))
        self.assertEqual(self.run_file("Merging things by hand\n")[0], 1)   # only git's own subjects

    def test_a_git_revert_subject_passes_but_still_needs_its_agent_line(self):
        self.assertEqual(commit_lint.lint('Revert "fix: a subject"\n\nThis reverts x.\n\nAgent: claude/opus-5.5'), [])
        self.assertTrue(commit_lint.lint('Revert "fix: a subject"\n\nThis reverts x.'))

    def test_crlf_line_endings_are_read_as_lines(self):
        self.assertEqual(commit_lint.lint(CLEAN.replace("\n", "\r\n") + "\r\n"), [])

    def test_a_git_failure_is_one_line_and_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "init", "-q", "-b", "main")
            out = io.StringIO()
            with redirect_stdout(out):
                code = commit_lint.main(["--range", "deadbeef..HEAD"], repo=Path(tmp))
            self.assertEqual(code, 2)
            self.assertTrue(out.getvalue().startswith("commit-lint: git failed: "))

    def test_the_diff_below_the_scissors_is_ignored(self):
        text = CLEAN + "\n" + commit_lint.SCISSORS + "\n# Do not modify the line above.\ndiff --git a/x b/x\n+x\n"
        self.assertEqual(self.run_file(text)[0], 0)

    def test_a_bad_message_fails_with_one_line_per_problem(self):
        code, out = self.run_file("Docs: x\nmore\nCo-Authored-By: someone\n")
        self.assertEqual(code, 1)
        self.assertEqual(len(out.splitlines()), 4, out)
        self.assertTrue(all(ln.startswith("commit-lint: message: ") for ln in out.splitlines()))


@unittest.skipUnless(shutil.which("git"), "git is needed")
class Range(unittest.TestCase):
    def test_each_bad_commit_is_named_and_merges_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "init", "-q", "-b", "main")
            git(tmp, "commit", "-q", "--allow-empty", message="chore: root\n\nAgent: claude/opus-5.5")
            base = git(tmp, "rev-parse", "HEAD")
            git(tmp, "commit", "-q", "--allow-empty", message=CLEAN)
            good = git(tmp, "rev-parse", "HEAD")
            git(tmp, "switch", "-q", "-c", "side", base)
            git(tmp, "commit", "-q", "--allow-empty",
                message="fix: side\n\nClaude-Session: x\n\nAgent: claude/opus-5.5")
            bad = git(tmp, "rev-parse", "HEAD")
            git(tmp, "switch", "-q", "main")
            git(tmp, "merge", "-q", "--no-ff", "side", message="Merge branch side")
            out = io.StringIO()
            with redirect_stdout(out):
                code = commit_lint.main(["--range", f"{base}..HEAD"], repo=Path(tmp))
            self.assertEqual(code, 1)
            self.assertEqual(out.getvalue(), f"commit-lint: {bad[:12]}: forbidden attribution on line 3 (Claude-Session:)\n")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(commit_lint.main(["--range", f"{base}..{good}"], repo=Path(tmp)), 0)
                self.assertEqual(commit_lint.main(["--range", f"{good}..{good}"], repo=Path(tmp)), 1)


if __name__ == "__main__":
    unittest.main()
