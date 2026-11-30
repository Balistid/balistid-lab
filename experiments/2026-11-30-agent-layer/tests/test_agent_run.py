"""Checks of harness/agent-run.sh that need no KVM, nginx or key: where the key directory may be, and the pinned config."""

import hashlib
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent / "harness"
SCRIPT = HARNESS / "agent-run.sh"
REPO = HERE.parents[2]
SHA = "0" * 64


def start(proxy_dir, *args):
    env = {"PATH": "/usr/bin", "ZDI_PROXY_DIR": str(proxy_dir), "ZDI_ACCEL": "tcg"}
    return subprocess.run(["/usr/bin/bash", str(SCRIPT), *args], capture_output=True, text=True, env=env, timeout=60)


class ProxyDir(unittest.TestCase):
    def test_a_directory_inside_the_repository_is_refused(self):
        with tempfile.TemporaryDirectory(dir=HERE) as inside:
            os.chmod(inside, 0o700)
            for mode in ([], ["dry", "work"]):
                with self.subTest(mode=mode):
                    got = start(inside, "img", SHA, "run", "t-work", *mode)
                    self.assertEqual(got.returncode, 2)
                    self.assertIn("inside the repository", got.stdout)

    def test_a_directory_outside_passes_that_check(self):
        with tempfile.TemporaryDirectory() as outside:
            os.chmod(outside, 0o700)
            got = start(outside, "img", SHA, "run", "t-work")
            self.assertNotIn("inside the repository", got.stdout)
            self.assertIn("STOP", got.stdout)   # the next check: no key.conf here

    def test_a_directory_others_can_read_is_refused(self):
        with tempfile.TemporaryDirectory() as outside:
            os.chmod(outside, 0o750)
            got = start(outside, "img", SHA, "run", "t-work")
            self.assertEqual(got.returncode, 2)
            self.assertIn("mode 0700", got.stdout)


class Pins(unittest.TestCase):
    def test_the_script_pins_this_directorys_config(self):
        pinned = re.search(r"^CONF_SHA=([0-9a-f]{64})\b", SCRIPT.read_text(), re.M).group(1)
        self.assertEqual(pinned, hashlib.sha256((HARNESS / "nginx.conf").read_bytes()).hexdigest())

    def test_the_config_forwards_one_path_and_sets_the_key_from_outside(self):
        conf = (HARNESS / "nginx.conf").read_text()
        self.assertEqual(re.findall(r"^\s*location\s+((?:= )?\S+)\s*\{", conf, re.M), ["= /v1/messages", "/"])
        self.assertEqual(re.findall(r"^\s*proxy_pass\s+(\S+);", conf, re.M), ["https://api.anthropic.com/v1/messages"])
        self.assertRegex(conf, r"(?m)^\s*include key\.conf;")
        self.assertNotRegex(conf, r"sk-ant-[a-z]+[0-9]*-")


if __name__ == "__main__":
    unittest.main()
