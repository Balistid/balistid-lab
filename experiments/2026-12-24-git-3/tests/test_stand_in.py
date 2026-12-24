"""whole-tools/git-new-default.sh in front of the installed git, which has to be 2.47 or later"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "whole-tools/git-new-default.sh"
SHA1 = "init.defaultObjectFormat=sha1"


class StandIn(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def format(self, *args, force="", config="", **env):
        """the hash of a repository that the stand-in makes with these arguments"""
        real = shutil.which("git")
        git, repo = self.dir / "git", self.dir / "repo"
        git.write_text(SCRIPT.read_text().replace("/opt/real-git/git", real).replace("@DEFAULT@", "sha256").replace("@FORCE@", force))
        git.chmod(0o755)
        (self.dir / "config").write_text(config)
        clean = {"PATH": os.environ["PATH"], "HOME": str(self.dir), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(self.dir / "config")}
        subprocess.run([git, *args, repo], env=clean | env, check=True, capture_output=True)
        return subprocess.run([real, "-C", repo, "rev-parse", "--show-object-format"], env=clean, check=True, capture_output=True, text=True).stdout.strip()

    def test_the_default_is_sha256(self):
        self.assertEqual(self.format("init"), "sha256")

    def test_it_gives_way_to_git_dash_c(self):
        self.assertEqual(self.format("-c", SHA1, "init", "--bare"), "sha1")

    def test_it_gives_way_to_the_option_of_git_init(self):
        self.assertEqual(self.format("init", "--object-format=sha1"), "sha1")

    def test_the_option_for_sha256_wins_over_git_dash_c(self):
        self.assertEqual(self.format("-c", SHA1, "init", "--object-format=sha256"), "sha256")

    def test_it_gives_way_to_the_variable(self):
        self.assertEqual(self.format("init", GIT_DEFAULT_HASH="sha1"), "sha1")

    def test_it_gives_way_to_a_config_file(self):
        self.assertEqual(self.format("init", config="[init]\n\tdefaultObjectFormat = sha1\n"), "sha1")

    def test_force_wins(self):
        self.assertEqual(self.format("init", force="sha1"), "sha1")


if __name__ == "__main__":
    unittest.main()
