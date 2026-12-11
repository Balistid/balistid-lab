"""The image workflow hands the reproducible image out only on manual dispatch, only when it equals expected.sha256,
and keeps it briefly (M5, F11)."""

import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
IMAGE = REPO / ".github" / "workflows" / "image.yml"
CI = REPO / ".github" / "workflows" / "ci.yml"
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


class LeaksJob(unittest.TestCase):
    """ci.yml's leaks job takes its checkers from the base and runs nothing of the change (#75)"""

    def setUp(self):
        text = CI.read_text()
        self.assertIn("\n  leaks:\n", text)
        self.job = re.split(r"\n  (?=[a-z-]+:\n)", text[text.index("\n  leaks:\n") + 1:])[0]

    def script(self, step):
        found = re.search(r"- name: " + re.escape(step) + r".*?\n        run: \|\n((?:          [^\n]*\n)+)", self.job + "\n", re.S)
        self.assertTrue(found, step)
        return textwrap.dedent(found[1])

    def bash(self, script, cwd, **env):
        return subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script], cwd=cwd, capture_output=True, text=True,
                              env={"PATH": os.environ["PATH"], "HOME": str(cwd), "GIT_CONFIG_NOSYSTEM": "1", **env})

    def test_the_checkers_and_the_config_come_from_the_base(self):
        self.assertIn("ref: ${{ github.event_name == 'pull_request' && github.event.pull_request.base.sha || "
                      "github.event.before }}\n          path: base", self.job)
        self.assertIn('sys.path.insert(0, "base/tools")', self.job)
        self.assertIn("--config base/.gitleaks.toml", self.job)

    def test_the_change_is_only_cloned_read_and_never_run(self):
        code = "\n".join(ln for ln in self.job.splitlines() if not ln.lstrip().startswith("#"))
        for known in ("          path: pr\n", 'host_data.main(pathlib.Path("pr"))', "git clone -q --bare --no-local pr ",
                      "git -C pr rev-parse HEAD"):
            self.assertEqual(code.count(known), 1, known)
            code = code.replace(known, "")
        self.assertNotRegex(code, r"\bpr\b")   # the change's directory is named nowhere else
        self.assertEqual(set(re.findall(r"uses: (\S+)", code)), {"actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"})
        self.assertNotRegex(code, r"working-directory|continue-on-error|\|\| true")

    def test_a_push_without_an_earlier_main_fails_with_a_reason(self):
        script = self.script("A push names the main it extends")
        with tempfile.TemporaryDirectory() as t:
            for before, rc in (("0" * 40, 1), ("", 1), ("6f900d4aecd6d97dc953f6addd152bca5243187b", 0)):
                out = self.bash(script, Path(t), BEFORE_SHA=before)
                self.assertEqual((out.returncode, "::error::" in out.stdout), (rc, rc == 1), before)

    @unittest.skipUnless(shutil.which("gitleaks") or os.environ.get("CI"), "gitleaks is needed (CI installs a pinned one)")
    def test_real_gitleaks_finds_a_key_that_a_later_commit_removed(self):
        step = "No host data or keys in the change's history"
        env = dict(re.findall(r"^          ([A-Z_]+): (\S+)$", self.job.split(step)[1], re.M))
        for line, rc in (("x", 0), ("aws = " + "AKIA" + "Q3EGR7XK2MNP5TLW", 1)):
            with tempfile.TemporaryDirectory() as t:
                root = Path(t)
                made = self.bash(f"""git init -q -b main pr; cd pr
                    git config user.name t; git config user.email t@example.invalid
                    echo 1 > a; git add a; git commit -qm one; echo '{line}' > b; echo 'b -diff' > .gitattributes
                    git add -A; git commit -qm two; echo y > b; git commit -qam three""", root)
                self.assertEqual(made.returncode, 0, made.stderr)
                (root / "base").mkdir()
                shutil.copy(REPO / ".gitleaks.toml", root / "base")
                (root / "temp" / "gitleaks").mkdir(parents=True)
                (root / "temp" / "gitleaks" / "gitleaks").symlink_to(shutil.which("gitleaks"))
                out = self.bash(self.script(step), root, RUNNER_TEMP=str(root / "temp"), **env)
                self.assertEqual((out.returncode, "3 commits scanned." in out.stdout, "leaks found: 1" in out.stdout),
                                 (rc, True, rc == 1), out.stdout + out.stderr)

    def history(self, scanned, rc=0):
        """the history step over a change of two commits and a merge, with a gitleaks that reports `scanned` commits"""
        script = self.script("No host data or keys in the change's history")
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            setup = """git init -q -b main pr; cd pr
                git config user.name t; git config user.email t@example.invalid
                echo 1 > a; git add a; git commit -qm one; git commit -q --allow-empty -m none; git switch -qc change; echo 2 > b
                mkdir .gitleaksignore; echo x > .gitleaksignore/k; echo '* !-bad~name' > .gitattributes
                git add -A; git commit -qm two; git switch -q --detach main; git merge -q --no-ff -m merge change"""
            made = self.bash(setup, root)
            self.assertEqual(made.returncode, 0, made.stderr)
            (root / "temp" / "gitleaks").mkdir(parents=True)
            fake = root / "temp" / "gitleaks" / "gitleaks"
            fake.write_text(f"""#!/bin/bash
                for last; do :; done
                [[ $(git -C "$last" rev-parse --is-bare-repository) == true && ! -e $last/.gitleaksignore ]] || exit 9
                [[ $(git -C "$last" check-attr bad~name b) == "" || $GIT_ATTR_SOURCE == 4b825dc* ]] || exit 7
                [[ "$*" == "git --config base/.gitleaks.toml --redact --no-banner --no-color --ignore-gitleaks-allow \\
--log-opts=--full-history --text HEAD $last" ]] || exit 8
                echo "INF {scanned}"; echo "INF no leaks found"; exit {rc}""")
            fake.chmod(0o755)
            env = dict(re.findall(r"^          ([A-Z_]+): (\S+)$", self.job.split("No host data or keys in the change's history")[1], re.M))
            return self.bash(script, root, RUNNER_TEMP=str(root / "temp"), **env)

    def test_a_whole_scan_passes_and_a_finding_fails(self):
        out = self.history("2 commits scanned.")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(self.history("2 commits scanned.", rc=1).returncode, 1)

    def test_an_incomplete_scan_fails_though_gitleaks_exits_0(self):
        for scanned in ("0 commits scanned.", "1 commits scanned.", "3 commits scanned.", "scan stopped",
                        "2 commits scanned.\nINF 2 commits scanned.",
                        '2 commits scanned."; echo "1:00PM ERR error=stderr is not empty'):
            out = self.history(scanned)
            self.assertEqual((out.returncode, "an incomplete scan fails" in out.stdout), (1, True), scanned)


if __name__ == "__main__":
    unittest.main()
