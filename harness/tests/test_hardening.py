"""Offline tests for the active harness. No test starts a VM or uses the network."""

import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from unittest import mock

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))
import boot_net
import proxy


class HarnessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.stack = self.enterContext(ExitStack())
        self.target = self.tmp / "target"
        self.target.mkdir()

    def new_run(self):
        parent = boot_net.walk(self.stack, self.tmp)
        path = self.tmp / "run"
        fd = self.stack.enter_context(boot_net.directory(parent, path.name, fresh=True))
        return boot_net.Run(path, fd, self.stack)

    def test_existing_or_symlinked_run_is_refused_before_build(self):
        runs = self.tmp / "runs"
        runs.mkdir()
        (runs / "link").symlink_to(self.target, target_is_directory=True)
        (runs / "existing").mkdir()
        with mock.patch.dict(os.environ, {"GWB_DIR": str(self.tmp)}, clear=True):
            with mock.patch.object(boot_net, "build") as build, redirect_stderr(io.StringIO()):
                for name in ("link", "existing"):
                    self.assertNotEqual(boot_net.main([name, "guest.sh"]), 0)
                build.assert_not_called()
        self.assertEqual(list(self.target.iterdir()), [])

    def test_out_symlink_is_refused_when_reserved(self):
        parent = boot_net.walk(self.stack, self.tmp)
        path = self.tmp / "run"
        fd = self.stack.enter_context(boot_net.directory(parent, path.name, fresh=True))
        (path / "out").symlink_to(self.target, target_is_directory=True)
        with self.assertRaises(FileExistsError):
            boot_net.Run(path, fd, self.stack)
        self.assertEqual(list(self.target.iterdir()), [])

    def test_out_replaced_after_reservation_is_refused(self):
        run = self.new_run()
        fd = self.tar_disk(run, "file")
        (run.path / "out").rename(run.path / "first-out")
        (run.path / "out").symlink_to(self.target, target_is_directory=True)
        with self.assertRaisesRegex(boot_net.HarnessError, "replaced"):
            boot_net.extract_output(run, fd)
        with self.assertRaisesRegex(boot_net.HarnessError, "replaced"):
            self.stack.close()
        self.assertEqual(list(self.target.iterdir()), [])

    def test_symlinked_log_and_budget_are_refused(self):
        run = self.new_run()
        sentinel = self.target / "file"
        sentinel.write_bytes(b"untouched")
        for name in ("net.jsonl", "net.jsonl.budget"):
            with self.subTest(name=name):
                (run.path / name).symlink_to(sentinel)
                with self.assertRaises(FileExistsError):
                    run.record(name)
        self.assertEqual(sentinel.read_bytes(), b"untouched")

    def tar_disk(self, run, name, kind=tarfile.REGTYPE):
        fd = run.anonymous()
        with os.fdopen(os.dup(fd), "wb") as stream, tarfile.open(fileobj=stream, mode="w") as archive:
            info = tarfile.TarInfo(name)
            info.type = kind
            info.linkname = str(self.target)
            if kind == tarfile.REGTYPE:
                info.size = 4
            archive.addfile(info, io.BytesIO(b"data") if info.size else None)
        return fd

    def test_unsafe_tar_members_are_refused(self):
        run = self.new_run()
        for name, kind in [
            ("link", tarfile.SYMTYPE),
            ("link", tarfile.LNKTYPE),
            ("device", tarfile.CHRTYPE),
            ("../target/file", tarfile.REGTYPE),
            ("a/../file", tarfile.REGTYPE),
            (str(self.target / "file"), tarfile.REGTYPE),
        ]:
            with self.subTest(name=name, kind=kind):
                with self.assertRaisesRegex(boot_net.HarnessError, "unsafe tar member"):
                    boot_net.extract_output(run, self.tar_disk(run, name, kind))
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertEqual(list((run.path / "out").iterdir()), [])

    def test_extracts_regular_nested_file(self):
        run = self.new_run()
        self.assertEqual(boot_net.extract_output(run, self.tar_disk(run, "./o/sub/file")), ["file"])
        self.assertEqual((run.path / "out/o/sub/file").read_bytes(), b"data")

    def test_backed_qcow2_rejected_before_an_image_tool_can_open_it(self):
        run = self.new_run()
        header = bytearray(104)
        header[:8] = b"QFI\xfb\0\0\0\x03"
        backing = b"base.qcow2"
        header[8:16] = len(header).to_bytes(8, "big")
        header[16:20] = len(backing).to_bytes(4, "big")
        image = self.tmp / "backed.qcow2"
        image.write_bytes(header + backing)
        with mock.patch.object(boot_net, "tool") as tool:
            with self.assertRaisesRegex(boot_net.HarnessError, "backing file"):
                run.stage(image)
            tool.assert_not_called()

    def test_data_image_swap_refused_at_qemu_entry_point(self):
        run = self.new_run()
        original = b"approved data"
        fd = run.anonymous()
        os.write(fd, original)
        expected = boot_net.digest(fd)
        run.record("data.img", fd, expected)
        visible = run.path / "data.img"
        visible.rename(run.path / "data.old")
        visible.write_bytes(b"different data")
        with mock.patch.object(boot_net.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(boot_net.HarnessError, "data.img"):
                boot_net.run_vm(run, [], (fd,), fd, 0)
            popen.assert_not_called()
        self.assertEqual(os.pread(fd, len(original), 0), original)
        with self.assertRaisesRegex(boot_net.HarnessError, "data.img"):
            self.stack.close()

    def test_in_place_data_edit_refused_and_cannot_change_runtime_copy(self):
        run = self.new_run()
        fd = run.anonymous()
        os.write(fd, b"before")
        run.record("data.img", fd, boot_net.digest(fd))
        (run.path / "data.img").write_bytes(b"edited")
        with self.assertRaisesRegex(boot_net.HarnessError, "run file changed"):
            run.verify()
        self.assertEqual(os.pread(fd, 6, 0), b"before")

    def test_proxy_reads_the_deny_snapshot_once(self):
        run = self.new_run()
        deny = self.tmp / "networks"
        original = b"8.8.8.8/32\n"
        deny.write_bytes(original)
        forward, log, budget, provenance = boot_net.forwarding(run, HARNESS / "proxy.py", deny)
        deny.write_text("8.8.4.4/32\n")
        command = shlex.split(forward.split("-cmd:", 1)[1])
        self.assertIn(f"deny sha256 {hashlib.sha256(original).hexdigest()}", provenance)
        with mock.patch.object(proxy.os, "open", wraps=os.open) as openn:
            with mock.patch.object(proxy, "first_bytes", return_value=("example.org", b"hello")):
                with mock.patch.object(proxy.socket, "getaddrinfo", return_value=[
                    (2, 1, 6, "", ("8.8.8.8", 443)),
                ]) as resolve:
                    self.assertEqual(proxy.main(command[3:]), 0)
        self.assertEqual(openn.call_count, 3)
        self.assertEqual(sum(call.args[0] == command[4] for call in openn.call_args_list), 1)
        self.assertEqual(resolve.call_count, 1)
        self.assertEqual(json.loads(os.pread(log, 4096, 0))["outcome"], "denied address")
        self.assertEqual(os.pread(budget, 10, 0), b"0000000000")
        # Execute the generated command too, exercising the procfs script path
        # and the fail-closed EOF handling without touching the network.
        completed = subprocess.run(command, input=b"", capture_output=True, timeout=5)
        self.assertEqual((completed.returncode, completed.stdout, completed.stderr), (0, b"", b""))

    def test_proxy_refuses_a_replaced_log_or_budget(self):
        deny = self.tmp / "deny"
        deny.write_bytes(b"8.8.8.8/32\n")
        log = self.tmp / "net.jsonl"
        budget = self.tmp / "net.jsonl.budget"
        sentinel = self.target / "file"
        sentinel.write_bytes(b"0000000000")
        log.symlink_to(sentinel)
        budget.write_bytes(b"0000000000")
        self.assertEqual(proxy.main([str(log), str(deny)]), 1)
        log.rename(self.tmp / "old-log")
        log.touch()
        budget.rename(self.tmp / "old-budget")
        budget.symlink_to(sentinel)
        self.assertEqual(proxy.main([str(log), str(deny)]), 1)
        self.assertEqual(sentinel.read_bytes(), b"0000000000")

    def test_proxy_budget_stops_at_cap(self):
        run = self.new_run()
        state = run.anonymous()
        os.write(state, f"{proxy.CAP_ALL - 2:010d}".encode())
        self.assertTrue(proxy.budget(state, 2))
        self.assertFalse(proxy.budget(state, 1))
        self.assertTrue(proxy.budget(state, -1))
        self.assertTrue(proxy.budget(state, 1))
        self.assertEqual(int(os.pread(state, 10, 0)), proxy.CAP_ALL)

    @unittest.skipUnless(all(shutil.which(x) for x in ("qemu-img", "mkfs.vfat", "mcopy", "genisoimage", "isoinfo")),
                         "requires offline disk-building tools")
    def test_build_real_disks_then_capture_qemu_invocation(self):
        img = self.tmp / "img"
        img.mkdir()
        base = img / boot_net.IMG_NAME
        subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(base), "32M"], check=True)
        guest = self.tmp / "guest"
        guest.write_bytes(b"echo approved\n")
        env = {"GWB_DIR": str(self.tmp), "GWB_NONET": "1"}
        path = self.tmp / "runs/test"

        def fake_vm(run, cmd, media, serial, deadline):
            self.assertNotIn("-netdev", cmd)
            self.assertEqual(cmd.count("-add-fd"), len(media))
            nodes = [json.loads(cmd[i + 1]) for i, arg in enumerate(cmd) if arg == "-blockdev"]
            self.assertEqual([node["file"]["filename"] for node in nodes],
                             [f"/dev/fdset/{i}" for i in range(1, 6)])
            self.assertEqual(nodes[1]["backing"], "base")
            self.assertEqual(os.pread(media[0], 4, 0), b"QFI\xfb")
            for name, fd in zip(("base.qcow2", "root.qcow2", "seed.iso", "data.img"), media):
                self.assertEqual(boot_net.digest(fd), hashlib.sha256((path / name).read_bytes()).hexdigest())
            config = boot_net.tool("isoinfo", "-i", boot_net.fd_path(media[2]), "-R", "-x", "/user-data",
                                   fds=(media[2],), capture=True)
            self.assertIn("/run/gwb/gwb.sh", config)
            result = boot_net.tool("mcopy", "-i", boot_net.fd_path(media[3]), "::gwb.sh", "-",
                                   fds=(media[3],), capture=True)
            self.assertEqual(result, guest.read_text())
            archive = self.tar_disk(run, "./o/result")
            os.pwrite(media[-1], os.pread(archive, 10240, 0), 0)
            return 0

        with mock.patch.dict(os.environ, env, clear=True):
            with mock.patch.object(boot_net, "IMG_SHA", hashlib.sha256(base.read_bytes()).hexdigest()):
                with mock.patch.object(boot_net, "run_vm", side_effect=fake_vm) as launch:
                    with redirect_stdout(io.StringIO()):
                        self.assertEqual(boot_net.main(["test", str(guest)]), 0)
                    launch.assert_called_once()
        self.assertEqual((path / "out/o/result").read_bytes(), b"data")
        chain = json.loads(boot_net.tool("qemu-img", "info", "--output=json", "--backing-chain",
                                         str(path / "root.qcow2"), capture=True))
        self.assertEqual([Path(node["filename"]).name for node in chain], ["root.qcow2", "base.qcow2"])
        provenance = (path / "provenance.txt").read_text()
        for filename in ("seed.iso", "root.qcow2", "data.img"):
            self.assertIn(f"{filename} sha256 {hashlib.sha256((path / filename).read_bytes()).hexdigest()}", provenance)


if __name__ == "__main__":
    unittest.main()
