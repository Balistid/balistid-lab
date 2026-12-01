"""The image workflow hands the reproducible image out only on manual dispatch and keeps it briefly (M5, F11)."""

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
IMAGE = REPO / ".github" / "workflows" / "image.yml"
BUILD = REPO / "experiments" / "2026-11-29-sandbox-walls" / "harness" / "repro" / "build.sh"


class ImageArtifact(unittest.TestCase):
    def test_the_upload_runs_on_manual_dispatch_only_and_expires_within_a_week(self):
        text = IMAGE.read_text()
        steps = [s for s in text.split("      - ") if "actions/upload-artifact@" in s]
        self.assertEqual(len(steps), 1)
        self.assertIn("if: github.event_name == 'workflow_dispatch'", steps[0])
        days = re.search(r"retention-days: ([0-9]+)", steps[0])
        self.assertTrue(days and 1 <= int(days.group(1)) <= 7)
        self.assertRegex(steps[0], r"actions/upload-artifact@[0-9a-f]{40} ")

    def test_the_image_leaves_the_container_only_after_the_build(self):
        text = BUILD.read_text()
        self.assertLess(text.index('repro/build.sh" inner || exit'), text.index("/out/repro.img.zst"))
        self.assertIn("if [[ -d /out ]]", text)


if __name__ == "__main__":
    unittest.main()
