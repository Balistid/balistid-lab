"""The image workflow hands the reproducible image out only on manual dispatch, only when it equals expected.sha256,
and keeps it briefly (M5, F11)."""

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
IMAGE = REPO / ".github" / "workflows" / "image.yml"
BUILD = REPO / "experiments" / "2026-11-29-sandbox-walls" / "harness" / "repro" / "build.sh"


class ImageArtifact(unittest.TestCase):
    def steps(self):
        return IMAGE.read_text().split("\n      - ")

    def test_the_upload_runs_on_manual_dispatch_only_and_expires_within_a_week(self):
        uploads = [s for s in self.steps() if "actions/upload-artifact@" in s and "name: lab-image" in s]
        self.assertEqual(len(uploads), 1)
        self.assertRegex(uploads[0], r"\Aif: github\.event_name == 'workflow_dispatch'\n")
        days = re.search(r"^\s*retention-days: ([0-9]+)$", uploads[0], re.M)
        self.assertTrue(days and 1 <= int(days.group(1)) <= 7)
        self.assertRegex(uploads[0], r"actions/upload-artifact@[0-9a-f]{40} ")

    def test_the_table_job_runs_on_manual_dispatch_only_and_boots_a_verified_image(self):
        text = IMAGE.read_text()
        job = text[text.index("\n  table:"):text.index("\n  same:")]
        self.assertRegex(job, r"\n    if: github\.event_name == 'workflow_dispatch'\n")
        self.assertIn("setpriv --no-new-privs bash run_vm.sh ci ci1", job)
        self.assertRegex(job, r"\n    needs: \[same\]")
        self.assertNotIn("ZDI_EXPLORATORY", text)   # run_vm.sh's verified.txt check stays on, workflow-wide

    def test_the_image_is_compared_with_expected_before_the_upload(self):
        steps = self.steps()
        check = next(i for i, s in enumerate(steps) if "expected.sha256" in s and "build.log" in s and "want" in s)
        upload = next(i for i, s in enumerate(steps) if "actions/upload-artifact@" in s and "name: lab-image" in s)
        self.assertLess(check, upload)
        self.assertRegex(steps[check], r"\Aif: github\.event_name == 'workflow_dispatch'\n")

    def test_the_image_leaves_the_container_only_after_a_successful_build(self):
        text = BUILD.read_text()
        self.assertRegex(text, r'(?m)^set -[a-z]*e')   # a failed inner build ends the script with its own status
        self.assertRegex(text, r'(?m)"\$H/repro/build\.sh" inner$')
        self.assertLess(text.index('repro/build.sh" inner'), text.index("/out/repro.img.zst"))
        self.assertIn("if [[ -d /out ]]", text)


if __name__ == "__main__":
    unittest.main()
