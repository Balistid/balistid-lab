"""tools/invisible_chars.py on scratch repositories and on this one (characters built with chr: an escape written by
an editing tool can come out as the character itself)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import invisible_chars  # noqa: E402

CHARS = [0x2028, 0x2029, 0x00A0, 0xFEFF, 0x200B, 0x200C, 0x200D, 0x2060]


def repo_with(files):
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    env = {"PATH": "/usr/bin", "HOME": tmp.name, "GIT_CONFIG_NOSYSTEM": "1"}
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", tmp.name, *args], check=True, capture_output=True, env=env)
    return tmp, root


class Check(unittest.TestCase):
    def test_each_character_in_each_source_kind_is_found_with_its_line(self):
        for code in CHARS:
            for name in ("a.py", "b.sh", "c.yml", "d.toml", "e.go", "f.yaml"):
                with self.subTest(char=hex(code), name=name):
                    tmp, root = repo_with({name: "ok\nx = 'a" + chr(code) + "b'\n"})
                    with tmp:
                        self.assertEqual(invisible_chars.check(root), [f"{name}:2: U+{code:04X}"])

    def test_a_line_separator_does_not_shift_the_line_number(self):
        tmp, root = repo_with({"a.py": "x = 1" + chr(0x2028) + "y = 2\nz = 3" + chr(0xFEFF) + "\n"})
        with tmp:
            self.assertEqual(invisible_chars.check(root), ["a.py:1: U+2028", "a.py:2: U+FEFF"])

    def test_run_data_and_other_files_are_not_checked(self):
        bad = "x" + chr(0x00A0) + "\n"
        tmp, root = repo_with({"experiments/e1/results/r/run.py": bad, "notes.md": bad, "data.json": bad,
                               "tools/clean.py": "x = 1\n"})
        with tmp:
            self.assertEqual(invisible_chars.check(root), [])

    def test_only_committed_content_counts(self):
        tmp, root = repo_with({"a.py": "x = 1\n"})
        with tmp:
            (root / "a.py").write_text("x" + chr(0x200B) + "\n", encoding="utf-8")
            self.assertEqual(invisible_chars.check(root), [])

    def test_main_exits_1_with_a_line_per_character(self):
        tmp, root = repo_with({"a.sh": "echo" + chr(0x00A0) + chr(0x00A0) + "x\n"})
        with tmp:
            self.assertEqual(invisible_chars.main(root), 1)


class Repo(unittest.TestCase):
    def test_this_repository_passes(self):
        self.assertEqual(invisible_chars.check(invisible_chars.REPO), [])


if __name__ == "__main__":
    unittest.main()
