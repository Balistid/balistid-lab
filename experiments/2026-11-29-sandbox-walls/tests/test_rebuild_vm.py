"""The VM rebuild (repro/rebuild-vm.sh) and the options it adds to run_vm.sh: run_vm.sh without them boots exactly as
before, the guest reaches only the listed hosts, and the host refuses inputs that do not match their pins."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent / "harness"
REBUILD = HARNESS / "repro" / "rebuild-vm.sh"
FAKE_QEMU = """#!/usr/bin/bash
if [[ ${1:-} == --version ]]; then echo "QEMU emulator version 0"; exit 0; fi
printf '%s\\n' "$@" > "$ZDI_TEST_ARGV"
for a in "$@"; do [[ $a == file:*.serial.log ]] && serial=${a#file:}; done
run=$(printf '%s\\n' "$@" | sed -n 's/.*zdirun=\\([a-z0-9]*\\).*/\\1/p')
echo "ZDI| END run=$run" > "$serial"
"""


def run_vm_argv(script_text, env_extra):
    """argv run_vm.sh gives QEMU, with a fake QEMU and a dummy kernel pinned in a temp copy of the script"""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        kernel = tmp / "vmlinuz"
        kernel.write_bytes(b"not a kernel\n")
        sha = subprocess.run(["sha256sum", str(kernel)], capture_output=True, text=True, check=True).stdout[:64]
        text, n = re.subn(r"^KERNEL_SHA=[0-9a-f]{64}$", f"KERNEL_SHA={sha}", script_text, flags=re.M)
        assert n == 1
        (tmp / "run_vm.sh").write_text(text)
        (tmp / "img1.img").write_bytes(b"\0" * 4096)
        (tmp / "repro").mkdir()
        (tmp / "repro" / "verified.txt").write_text("")
        (tmp / "bin").mkdir()
        (tmp / "bin" / "qemu-system-x86_64").write_text(FAKE_QEMU)
        os.chmod(tmp / "bin" / "qemu-system-x86_64", 0o755)
        env = {"PATH": f"{tmp / 'bin'}:/usr/bin:/bin", "KERNEL": str(kernel), "ZDI_EXPLORATORY": "1",
               "ZDI_TEST_ARGV": str(tmp / "argv"), **env_extra}
        subprocess.run(["setpriv", "--no-new-privs", "bash", str(tmp / "run_vm.sh"), "img1", "run1"], env=env,
                       cwd=tmp, check=True, capture_output=True)
        return [a.replace(str(tmp), "<tmp>") for a in (tmp / "argv").read_text().splitlines()]


@unittest.skipUnless(shutil.which("setpriv") and shutil.which("git"), "setpriv and git are needed")
class RunVm(unittest.TestCase):
    def test_without_the_new_options_qemu_gets_the_parent_commits_argv(self):
        now = (HARNESS / "run_vm.sh").read_text()
        parent = subprocess.run(["git", "-C", str(HARNESS), "show", "f32f2411e7441219cec79b9aec09b24eec462e36:experiments/2026-11-29-sandbox-walls/"
                                 "harness/run_vm.sh"], capture_output=True, text=True)
        if parent.returncode != 0:
            self.skipTest("the parent commit f32f241 is not in this clone (a shallow CI checkout)")
        for extra in ({}, {"ZDI_NET_FWD": "/usr/bin/true"}):
            with self.subTest(extra=extra):
                self.assertEqual(run_vm_argv(now, extra), run_vm_argv(parent.stdout, extra))

    def test_the_new_options_reach_qemu(self):
        argv = run_vm_argv((HARNESS / "run_vm.sh").read_text(), {
            "ZDI_ACCEL": "kvm", "ZDI_MEM": "6144", "ZDI_EXTRA_DRIVE": "/x.img",
            "ZDI_NET_FWDS": "tcp:10.0.2.101:443-cmd:socat - TCP:a.example:443\ntcp:10.0.2.102:443-cmd:socat - TCP:b.example:443"})
        self.assertIn("kvm", argv)
        self.assertIn("6144", argv)
        self.assertIn("file=/x.img,format=raw,if=none,id=d2", argv)
        self.assertIn("user,id=n0,restrict=on,guestfwd=tcp:10.0.2.101:443-cmd:socat - TCP:a.example:443,"
                      "guestfwd=tcp:10.0.2.102:443-cmd:socat - TCP:b.example:443", argv)

    def test_a_forward_with_a_comma_is_refused(self):   # a comma would add options to -netdev (restrict=off)
        with self.assertRaises(subprocess.CalledProcessError):
            run_vm_argv((HARNESS / "run_vm.sh").read_text(),
                        {"ZDI_NET_FWDS": "tcp:10.0.2.101:443-cmd:socat - TCP:a.example:443,restrict=off"})


class Rebuild(unittest.TestCase):
    def test_every_guest_name_has_exactly_its_own_forward_to_port_443(self):
        out = subprocess.run(["bash", str(REBUILD), "plan"], capture_output=True, text=True, check=True).stdout
        hosts = [l.split("\t")[1].split() for l in out.splitlines() if l.startswith("hosts\t")]
        fwds = [l.split("\t")[1] for l in out.splitlines() if l.startswith("fwd\t")]
        self.assertEqual(len(hosts), len(fwds))
        self.assertEqual(len({ip for ip, _ in hosts}), len(hosts))
        for (ip, name), fwd in zip(hosts, fwds):
            self.assertEqual(fwd, f"tcp:{ip}:443-cmd:socat - TCP:{name}:443")
            self.assertRegex(name, r"^[a-z0-9.-]+$")
        self.assertIn("archive.archlinux.org", [n for _, n in hosts])

    def test_a_file_that_is_not_its_pin_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "blob"
            f.write_bytes(b"blob\n")
            good = subprocess.run(["sha256sum", str(f)], capture_output=True, text=True, check=True).stdout[:64]
            for want, rc in ((good, 0), ("0" * 64, 3), ("not-a-sha", 3), ("", 3)):
                with self.subTest(want=want):
                    r = subprocess.run(["bash", "-c", f'source "{REBUILD}" --lib; check_sha "$1" "$2"', "x", str(f), want],
                                       capture_output=True)
                    self.assertEqual(r.returncode, rc)

    def test_no_tool_reads_a_config_an_agent_can_write(self):
        env = subprocess.run(["bash", "-c", f'source "{REBUILD}" --lib; echo "$GIT_CONFIG_GLOBAL|$GIT_CONFIG_NOSYSTEM|'
                              f'$GIT_TEMPLATE_DIR|${{G[*]}}"'], capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(env, "/dev/null|1||git -c core.hooksPath=/dev/null -c core.fsmonitor=false")
        text = REBUILD.read_text()
        code = [l for l in text.splitlines() if not l.lstrip().startswith("#")]
        self.assertFalse([l for l in code if re.search(r"(^|[(\s])curl (?!-q )", l)], "every curl starts with -q")
        self.assertFalse([l for l in code if re.search(r"(^|[(\s;&|])git ", l) and "G=(git" not in l],
                         "every git goes through G")

    def test_the_verdict_is_the_hosts_hash_not_the_guests_line(self):
        text = REBUILD.read_text()
        self.assertIn('[[ $rc == 0 && $got == "$WANT" ]]', text)
        self.assertRegex(text, r'got=\$\(zstd -qdc "\$W/repro.img.zst" \| sha256sum')

    def test_the_commit_must_be_a_full_sha(self):
        for bad in ("HEAD", "585244c", "main"):
            with self.subTest(commit=bad):
                r = subprocess.run(["bash", str(REBUILD), "spike", bad], capture_output=True, text=True)
                self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
