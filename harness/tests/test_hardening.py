"""Offline tests for the active harness. No test starts a VM or uses the network."""

import errno
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from types import SimpleNamespace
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

    def tar_disk(self, run, name, kind=tarfile.REGTYPE, *, mode="w", pax_headers=None):
        fd = run.anonymous()
        with os.fdopen(os.dup(fd), "wb") as stream, tarfile.open(fileobj=stream, mode=mode) as archive:
            info = tarfile.TarInfo(name)
            info.type = kind
            info.linkname = str(self.target)
            if pax_headers:
                info.pax_headers = pax_headers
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

    def test_sparse_tar_is_refused_before_extraction(self):
        run = self.new_run()
        sparse = self.tar_disk(run, "gnu-sparse", tarfile.GNUTYPE_SPARSE)
        pax = self.tar_disk(run, "pax-sparse", pax_headers={
            "GNU.sparse.map": "0,4", "GNU.sparse.size": str(64 << 20),
        })
        for fd in (sparse, pax):
            with self.assertRaisesRegex(boot_net.HarnessError, "unsafe tar member"):
                boot_net.extract_output(run, fd)
        self.assertEqual(list((run.path / "out").iterdir()), [])

    def test_extract_output_checks_member_type_without_private_tar_hook(self):
        run = self.new_run()
        with mock.patch.object(boot_net, "OutputTarInfo", tarfile.TarInfo):
            for kind in (tarfile.SYMTYPE, tarfile.CONTTYPE, tarfile.GNUTYPE_SPARSE):
                with self.subTest(kind=kind):
                    fd = self.tar_disk(run, "sub/file", kind)
                    with self.assertRaisesRegex(boot_net.HarnessError, "unsafe tar member"):
                        boot_net.extract_output(run, fd)
            fd = self.tar_disk(run, "pax-sparse", pax_headers={
                "GNU.sparse.map": "0,0", "GNU.sparse.size": "0",
            })
            with self.assertRaisesRegex(boot_net.HarnessError, "unsafe tar member"):
                boot_net.extract_output(run, fd)
        self.assertEqual(list((run.path / "out").iterdir()), [])

    def test_compressed_tar_is_refused(self):
        run = self.new_run()
        with self.assertRaises(tarfile.ReadError):
            boot_net.extract_output(run, self.tar_disk(run, "file", mode="w:gz"))
        self.assertEqual(list((run.path / "out").iterdir()), [])

    def test_tar_byte_limit_is_cumulative(self):
        run = self.new_run()
        fd = run.anonymous()
        with os.fdopen(os.dup(fd), "wb") as stream, tarfile.open(fileobj=stream, mode="w") as archive:
            for name in ("first", "second"):
                info = tarfile.TarInfo(name)
                info.size = 4
                archive.addfile(info, io.BytesIO(b"data"))
        with mock.patch.object(boot_net, "MAX_OUTPUT_BYTES", 7):
            with self.assertRaisesRegex(boot_net.HarnessError, "byte limit"):
                boot_net.extract_output(run, fd)
        self.assertEqual((run.path / "out/first").read_bytes(), b"data")
        self.assertFalse((run.path / "out/second").exists())

    def test_tar_member_limit_includes_root_markers(self):
        run = self.new_run()
        fd = run.anonymous()
        with os.fdopen(os.dup(fd), "wb") as stream, tarfile.open(fileobj=stream, mode="w") as archive:
            for name in (".", "too-many"):
                info = tarfile.TarInfo(name)
                info.type = tarfile.DIRTYPE
                archive.addfile(info)
        with mock.patch.object(boot_net, "MAX_OUTPUT_MEMBERS", 1):
            with self.assertRaisesRegex(boot_net.HarnessError, "member limit"):
                boot_net.extract_output(run, fd)
        self.assertEqual(list((run.path / "out").iterdir()), [])

    def test_tar_entry_limit_includes_implied_directories(self):
        run = self.new_run()
        with mock.patch.object(boot_net, "MAX_OUTPUT_MEMBERS", 2):
            with self.assertRaisesRegex(boot_net.HarnessError, "entry limit"):
                boot_net.extract_output(run, self.tar_disk(run, "a/b/file"))
        self.assertFalse((run.path / "out/a/b/file").exists())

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

    def test_copy_reflinks_when_supported(self):
        run = self.new_run()
        src, dst = run.anonymous(), run.anonymous()
        os.write(src, b"source")
        try:
            fcntl.ioctl(dst, boot_net.FICLONE, src)
        except OSError as exc:
            if exc.errno not in (errno.EXDEV, errno.ENOTTY, errno.EOPNOTSUPP, errno.EINVAL, errno.ENOSYS):
                raise
            self.skipTest("workspace filesystem does not support FICLONE")
        with mock.patch.object(boot_net.os, "pread", side_effect=AssertionError("fell back to copying")):
            boot_net.copy_disk(src, dst)
        os.pwrite(src, b"edited", 0)
        self.assertEqual(os.pread(dst, 6, 0), b"source")

    def test_copy_falls_back_when_reflink_is_unavailable(self):
        run = self.new_run()
        src, dst = run.anonymous(), run.anonymous()
        os.pwrite(src, b"tail", 1 << 20)
        os.write(dst, b"old content")
        with mock.patch.object(boot_net.fcntl, "ioctl", side_effect=OSError(errno.EXDEV, "cross-device")):
            boot_net.copy_disk(src, dst)
        self.assertEqual(boot_net.digest(src), boot_net.digest(dst))

    def test_low_disk_space_refuses_boot_before_copying_base(self):
        img = self.tmp / "img"
        img.mkdir()
        (img / boot_net.IMG_NAME).write_bytes(b"base")
        minimum = boot_net.OUT_DISK_BYTES + boot_net.FREE_SPACE_RESERVE + 4
        low = SimpleNamespace(f_bavail=minimum - 1, f_frsize=1)
        with (mock.patch.dict(os.environ, {"GWB_DIR": str(self.tmp)}, clear=True),
              mock.patch.object(boot_net.os, "fstatvfs", return_value=low),
              mock.patch.object(boot_net, "copy_disk") as copy,
              mock.patch.object(boot_net, "run_vm") as launch,
              redirect_stderr(io.StringIO()) as errors):
            self.assertEqual(boot_net.main(["test", "guest.sh"]), 1)
        self.assertIn(f"{minimum} required", errors.getvalue())
        copy.assert_not_called()
        launch.assert_not_called()

    def test_space_is_rechecked_before_vm_start(self):
        minimum = boot_net.OUT_DISK_BYTES + boot_net.FREE_SPACE_RESERVE
        low = SimpleNamespace(f_bavail=minimum - 1, f_frsize=1)

        def fake_build(run, name, script, extras, grow, *, image, image_sha, seed_iso, data_image):
            self.assertEqual((image, image_sha, seed_iso, data_image), (None, None, None, None))
            return tuple(run.anonymous() for _ in range(4)), []

        with (mock.patch.dict(os.environ, {"GWB_DIR": str(self.tmp)}, clear=True),
              mock.patch.object(boot_net.os, "fstatvfs", return_value=low),
              mock.patch.object(boot_net, "build", side_effect=fake_build),
              mock.patch.object(boot_net, "run_vm") as launch,
              redirect_stderr(io.StringIO()) as errors):
            self.assertEqual(boot_net.main(["test", "guest.sh"]), 1)
        self.assertIn("insufficient space", errors.getvalue())
        launch.assert_not_called()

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
        with mock.patch.object(boot_net.socket, "socket"):
            _, proxy_fds, provenance = boot_net.forwarding(run, HARNESS / "proxy.py", deny)
        _, _, log, snapshot, budget = proxy_fds
        deny.write_text("8.8.4.4/32\n")
        args = [boot_net.fd_path(log), boot_net.fd_path(snapshot), "--runtime-budget",
                boot_net.fd_path(budget), "supervisor"]
        self.assertIn(f"deny sha256 {hashlib.sha256(original).hexdigest()}", provenance)
        with (mock.patch.object(proxy.os, "open", wraps=os.open) as openn,
              mock.patch.object(proxy, "check_parent", return_value=lambda: True)):
            with mock.patch.object(proxy, "first_bytes", return_value=("example.org", b"hello")):
                with mock.patch.object(proxy.socket, "getaddrinfo", return_value=[
                    (2, 1, 6, "", ("8.8.8.8", 443)),
                ]) as resolve:
                    self.assertEqual(proxy.main(args), 0)
        self.assertEqual(openn.call_count, 3)
        self.assertEqual(sum(call.args[0] == args[1] for call in openn.call_args_list), 1)
        self.assertEqual(resolve.call_count, 1)
        self.assertEqual(json.loads(os.pread(log, 4096, 0))["outcome"], "denied address")
        self.assertEqual(os.pread(budget, 10, 0), b"0000000000")

    def proxy_forwarding(self, run, deny):
        deny.write_text("8.8.8.8/32\n")
        try:
            return boot_net.forwarding(run, HARNESS / "proxy.py", deny)
        except PermissionError as exc:
            self.skipTest(f"Unix socket bind prohibited: {exc}")

    def test_guestfwd_hands_off_direct_and_detached_connections(self):
        run = self.new_run()
        forward, proxy_fds, _ = self.proxy_forwarding(run, self.tmp / "networks")
        _, _, log, _, _ = proxy_fds
        command = shlex.split(forward.split("-cmd:", 1)[1])
        # Keep the QEMU stand-in alive until both the helper and proxy
        # close the connection. Exercise direct and detached helpers.
        stub = """\
import os
import sys
read_end, write_end = os.pipe()
if os.fork() == 0:
    if sys.argv[1] == "detached" and os.fork() != 0:
        os._exit(0)
    os.dup2(write_end, 1)
    os.execv(sys.argv[2], sys.argv[2:])
os.close(write_end)
assert os.read(read_end, 1) == b""
"""
        for mode in ("direct", "detached"):
            with self.subTest(mode=mode):
                serial = run.anonymous()
                cmd = [sys.executable, "-I", "-c", stub, mode, *command]
                self.assertEqual(boot_net.run_vm(run, cmd, (), serial, time.monotonic() + 4,
                                                 proxy_fds=proxy_fds), 0)
        records = os.pread(log, 4096, 0).splitlines()
        self.assertEqual([json.loads(r)["outcome"] for r in records],
                         ["error ValueError", "error ValueError"])

    def test_launcher_death_kills_qemu_and_inherited_proxy(self):
        run = self.new_run()
        forward, proxy_fds, _ = self.proxy_forwarding(run, self.tmp / "networks")
        command = shlex.split(forward.split("-cmd:", 1)[1])
        _, staged_proxy, *_ = proxy_fds
        # Use the staged inode to announce that the proxy has exec'd.
        os.ftruncate(staged_proxy, 0)
        os.pwrite(staged_proxy, b'import time\nprint("proxy", flush=True)\ntime.sleep(30)\n', 0)
        stub = """\
import os
import subprocess
import sys
import time
print(os.getppid(), flush=True)
subprocess.run(sys.argv[1:], check=True)
time.sleep(30)
"""
        read_end, write_end = os.pipe()
        self.addCleanup(os.close, read_end)
        self.addCleanup(os.close, write_end)
        cmd = [sys.executable, "-I", "-c", stub, *command]
        launch = boot_net.timeout_command(cmd, 5, read_end, (), proxy_fds)
        with subprocess.Popen(launch, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              pass_fds=(read_end, *proxy_fds), start_new_session=True) as proc:
            try:
                # Read both readiness lines with a deadline even on regression.
                data = b""
                deadline = time.monotonic() + 4
                while data.count(b"\n") < 2:
                    self.assertTrue(select.select([proc.stdout], [], [], max(0, deadline - time.monotonic()))[0])
                    chunk = os.read(proc.stdout.fileno(), 1024)
                    self.assertTrue(chunk, data)
                    data += chunk
                launcher, proxy_ready = data.splitlines()
                self.assertEqual(proxy_ready, b"proxy")
                os.kill(int(launcher), signal.SIGKILL)
                self.assertEqual(proc.communicate(timeout=2)[0], b"")
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_launcher_death_kills_qemu_without_forwarding(self):
        read_end, write_end = os.pipe()
        self.addCleanup(os.close, read_end)
        self.addCleanup(os.close, write_end)
        stub = "import os, time; print(os.getppid(), flush=True); time.sleep(30)"
        cmd = [sys.executable, "-I", "-c", stub]
        launch = boot_net.timeout_command(cmd, 5, read_end, (), ())
        with subprocess.Popen(launch, stdout=subprocess.PIPE, pass_fds=(read_end,),
                              start_new_session=True) as proc:
            try:
                self.assertTrue(select.select([proc.stdout], [], [], 4)[0])
                launcher = int(proc.stdout.readline())
                os.kill(launcher, signal.SIGKILL)
                self.assertEqual(proc.communicate(timeout=2)[0], b"")
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def test_timeout_stops_a_stalled_vm_command_without_qemu(self):
        run = self.new_run()
        serial = run.anonymous()
        cmd = [sys.executable, "-I", "-c", "import time; time.sleep(20)"]
        rc = boot_net.run_vm(run, cmd, (), serial, time.monotonic() + 0.3)
        self.assertEqual(rc, 124)

    def test_serial_cap_stops_a_writing_vm_command_without_qemu(self):
        run = self.new_run()
        serial = run.anonymous()
        cmd = [sys.executable, "-I", "-c",
               "import os, time; os.write(2, b'x' * 8192); time.sleep(20)"]
        with mock.patch.object(boot_net, "SERIAL_BYTES", 4096):
            rc = boot_net.run_vm(run, cmd, (), serial, time.monotonic() + 4, private=True)
        self.assertEqual(rc, boot_net.SERIAL_LIMIT_RC)
        self.assertEqual(os.pread(serial, 8192, 0), b"x" * 4096)

    def test_timeout_escalates_and_preserves_inherited_media_descriptors(self):
        run = self.new_run()
        serial, media = run.anonymous(), run.anonymous()
        os.write(media, b"media payload")
        stub = ("import os, signal, sys, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                "print(os.pread(int(sys.argv[1]), 20, 0).decode(), flush=True); time.sleep(20)")
        cmd = [sys.executable, "-I", "-c", stub, str(media)]
        with mock.patch.object(boot_net, "KILL_AFTER", 1):
            rc = boot_net.run_vm(run, cmd, (media,), serial, time.monotonic() + 0.5)
        self.assertEqual(rc, -signal.SIGKILL)
        self.assertEqual(os.pread(serial, 100, 0), b"media payload\n")

    def test_proxy_refuses_wrong_or_reused_supervisor_before_opening_files(self):
        for parent_stat, supervisor_stat in (((99, 123), (1, 200)), ((50, 123), (1, 201))):
            with self.subTest(parent=parent_stat, supervisor=supervisor_stat):
                with (mock.patch.object(proxy.os, "getppid", return_value=60),
                      mock.patch.object(proxy, "process_stat",
                                        side_effect={60: parent_stat, 50: (40, 100), 40: supervisor_stat}.__getitem__),
                      mock.patch.object(proxy.time, "sleep"),
                      mock.patch.object(proxy, "open_file") as opened):
                    self.assertEqual(proxy.main(["log", "deny", "--runtime-budget", "budget", "50:100:40:200"]), 1)
                opened.assert_not_called()

    def test_proxy_rechecks_supervisor_after_start(self):
        processes = {60: (50, 123), 50: (40, 100), 40: (1, 200)}
        with (mock.patch.object(proxy.os, "getppid", return_value=60),
              mock.patch.object(proxy, "process_stat", side_effect=processes.__getitem__)):
            alive = proxy.check_parent("50:100:40:200")
            self.assertTrue(alive())
            processes[40] = (1, 201)
            self.assertFalse(alive())

    def test_both_entry_points_refuse_to_run_without_isolation(self):
        for name in ("boot_net.py", "proxy.py"):
            with self.subTest(name=name):
                result = subprocess.run([sys.executable, "-S", str(HARNESS / name)], capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, b"")
                if name == "boot_net.py":
                    self.assertIn(b"python3 -I", result.stderr)

    def test_both_deny_checks_require_a_global_ipv4_network(self):
        run = self.new_run()
        deny = self.tmp / "deny"
        for text in ("2606:4700:4700::1111/128\n", "10.0.0.0/8\n", "224.0.0.0/4\n"):
            with self.subTest(deny=text):
                deny.write_text(text)
                with self.assertRaisesRegex(boot_net.HarnessError, "global IPv4"):
                    boot_net.forwarding(run, HARNESS / "proxy.py", deny)
                self.assertIsNone(proxy.denied_networks(str(deny)))

    def test_serial_tail_escapes_control_characters_and_keeps_only_last_30_lines(self):
        run = self.new_run()
        serial = run.anonymous()
        os.write(serial, b"discard\n" + b"kept\n" * 29 + b"end\x1b]52\t\b\r\xff\n" + "\u202e".encode())
        lines = boot_net.serial_tail(serial).split("\n")
        self.assertEqual(len(lines), 30)
        self.assertNotIn("discard", lines)
        self.assertEqual(lines[-2:], [r"end\x1b]52\t\x08\r\xff", r"\u202e"])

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

        def fake_vm(run, cmd, media, serial, deadline, *, proxy_fds, relay_fds, private):
            self.assertEqual(proxy_fds, ())
            self.assertEqual(relay_fds, ())
            self.assertFalse(private)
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
