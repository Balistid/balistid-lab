"""ci.yml's step "An image input changes only with a new image pin", run on real git ranges in a scratch repository."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

CI = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml"
H = "experiments/2026-11-29-sandbox-walls/harness"
PIN = "# what repro/build.sh must print\nimage aaaa\nkernel kkkk\n"
ENV = {"PATH": "/usr/bin:/bin", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_NOSYSTEM": "1", "HOME": "/nonexistent"}


def step():
    text = CI.read_text()
    start = text.index("      - name: An image input changes only with a new image pin")
    run = text.index("run: |", start)
    end = text.index("      - name:", run)
    return "\n".join(line[10:] for line in text[run:end].splitlines()[1:])


class PinGuard(unittest.TestCase):
    def run_case(self, change, base=None):
        with tempfile.TemporaryDirectory() as repo:
            def git(*args):
                return subprocess.run(["git", "-C", repo, *args], env=ENV, capture_output=True, text=True, check=True).stdout

            files = {f"{H}/guest/launch.sh": "a\n", f"{H}/repro/expected.sha256": PIN, f"{H}/make_result.py": "x\n",
                     ".github/workflows/image.yml": "env:\n  CONTAINER: \"one\"\n  OTHER: 1\n"}
            git("init", "-q")
            for name, body in files.items():
                Path(repo, name).parent.mkdir(parents=True, exist_ok=True)
                Path(repo, name).write_text(body)
            git("add", "-A")
            git("commit", "-q", "-m", "base")
            change(Path(repo), git)
            git("add", "-A")
            git("commit", "-q", "--allow-empty", "-m", "change")
            base = base or git("rev-parse", "HEAD~1").strip()
            # as the runner runs a run block: bash -e, no pipefail of its own
            out = subprocess.run(["bash", "-e", "-c", step()], cwd=repo, env=ENV | {"BASE": base}, capture_output=True,
                                 text=True)
            return out.returncode

    def test_an_image_input_without_a_new_image_line_fails(self):
        cases = {
            "edit in guest/": lambda r, g: (r / H / "guest/launch.sh").write_text("b\n"),
            "rename out of guest/": lambda r, g: g("mv", f"{H}/guest/launch.sh", f"{H}/launch.sh"),
            "a name git would quote": lambda r, g: (r / H / "guest/né \"q\".json").write_text("{}\n"),
            "the build container": lambda r, g: (r / ".github/workflows/image.yml").write_text(
                "env:\n  CONTAINER: \"two\"\n  OTHER: 1\n"),
            "a comment in the pin only": lambda r, g: ((r / H / "guest/launch.sh").write_text("b\n"),
                                                       (r / H / "repro/expected.sha256").write_text(PIN + "# x\n")),
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.assertEqual(self.run_case(change), 1)

    def test_a_base_outside_the_clone_fails(self):
        self.assertEqual(self.run_case(lambda r, g: (r / H / "guest/launch.sh").write_text("b\n"), base="0" * 40), 1)
        self.assertEqual(self.run_case(lambda r, g: (r / H / "make_result.py").write_text("y\n"), base="0" * 40), 1)

    def test_a_new_image_line_or_a_host_only_change_passes(self):
        cases = {
            "input with a new image line": lambda r, g: ((r / H / "guest/launch.sh").write_text("b\n"),
                                                         (r / H / "repro/expected.sha256").write_text(PIN.replace("aaaa", "bbbb"))),
            "host script": lambda r, g: (r / H / "make_result.py").write_text("y\n"),
            "image.yml without the container": lambda r, g: (r / ".github/workflows/image.yml").write_text(
                "env:\n  CONTAINER: \"one\"\n  OTHER: 2\n"),
            "nothing": lambda r, g: None,
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.assertEqual(self.run_case(change), 0)


if __name__ == "__main__":
    unittest.main()
