import errno
import hashlib
import importlib.util
import io
import os
from pathlib import Path
import shlex
import socket
import stat
import struct
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch


spec = importlib.util.spec_from_file_location(
    "boot_net", Path(__file__).resolve().parents[1] / "boot_net.py")
boot_net = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot_net)


def qcow_header(incompatible=0, backing_offset=0):
    header = bytearray(104)
    header[:4] = b"QFI\xfb"
    header[4:8] = (3).to_bytes(4, "big")
    header[8:16] = backing_offset.to_bytes(8, "big")
    header[72:80] = incompatible.to_bytes(8, "big")
    return header


class RelayBootTests(unittest.TestCase):
    def setUp(self):
        self.temp = self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd()))
        self.root = Path(self.temp).resolve()
        os.chmod(self.root, 0o700)
        self.relay_dir = self.root / "private"
        self.relay_dir.mkdir(0o700)
        self.relay_path = self.relay_dir / "api.sock"
        self.store = self.root / "store"
        self.store.mkdir()
        self.image = self.root / "installed.qcow2"
        self.image.write_bytes(qcow_header())
        self.seed = self.root / "seed.iso"
        self.seed.write_bytes(b"fixture seed")
        self.data = self.root / "data.img"
        self.data.write_bytes(b"fixture data")
        self.allowlist = self.root / "images.sha256"

    def socket_inode(self, path):
        # The launcher checks the inode type. No socket listener is needed.
        os.mknod(path, stat.S_IFSOCK | 0o600)

    def env(self, **overrides):
        return patch.dict(os.environ, {"GWB_DIR": str(self.store), **overrides}, clear=True)

    def image_env(self, sha, **overrides):
        return self.env(GWB_IMAGE=str(self.image), GWB_IMAGE_SHA256=sha,
                        GWB_SEED_ISO=str(self.seed), GWB_DATA_IMAGE=str(self.data), **overrides)

    def trusted_allowlist(self, content):
        self.allowlist.write_text(content, encoding="ascii")
        self.allowlist.chmod(0o644)
        self.enterContext(patch.object(boot_net, "__file__", str(self.root / "boot_net.py")))
        actual_fstat = os.fstat
        allowlist_inode = boot_net.identity(self.allowlist.stat())

        def stat_as_root(fd):
            st = actual_fstat(fd)
            if boot_net.identity(st) != allowlist_inode:
                return st
            return SimpleNamespace(st_uid=0, **{
                key: getattr(st, key) for key in
                ("st_mode", "st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")})

        self.enterContext(patch.object(boot_net.os, "fstat", side_effect=stat_as_root))

    def test_refuses_unlisted_image_before_creating_run(self):
        self.trusted_allowlist("a" * 64 + "\n")
        with self.image_env("b" * 64), self.assertRaisesRegex(boot_net.HarnessError, "absent"):
            boot_net.boot("trial", None, [])
        self.assertFalse((self.store / "runs").exists())

    def test_allowlist_is_opened_without_following_symlinks(self):
        self.enterContext(patch.object(boot_net, "__file__", str(self.root / "boot_net.py")))
        self.allowlist.symlink_to(self.image)
        with self.image_env("b" * 64), self.assertRaisesRegex(boot_net.HarnessError, "regular file"):
            boot_net.boot("trial", None, [])

    def test_refuses_group_writable_allowlist(self):
        sha256 = "a" * 64
        self.trusted_allowlist(sha256 + "\n")
        self.allowlist.chmod(0o664)
        with self.image_env(sha256), self.assertRaisesRegex(boot_net.HarnessError, "root-owned"):
            boot_net.boot("trial", None, [])

    def test_refuses_digest_mismatch_on_staged_image(self):
        self.trusted_allowlist("a" * 64 + "\n")
        with self.image_env("a" * 64), self.assertRaisesRegex(boot_net.HarnessError, "sha256 differs"):
            boot_net.boot("trial", None, [])

    def test_refuses_qcow2_host_dependencies(self):
        for index, (header, error) in enumerate((
            (qcow_header(backing_offset=104), "backing file"),
            (qcow_header(incompatible=4), "external data file"),
        )):
            with self.subTest(error=error):
                self.image.write_bytes(header)
                sha256 = hashlib.sha256(header).hexdigest()
                self.allowlist.write_text(sha256 + "\n", encoding="ascii")
                if index == 0:
                    self.trusted_allowlist(sha256 + "\n")
                with self.image_env(sha256), self.assertRaisesRegex(boot_net.HarnessError, error):
                    boot_net.boot(f"trial{index}", None, [])

    def test_refuses_symlink_and_non_socket(self):
        real_socket = self.relay_dir / "real.sock"
        self.socket_inode(real_socket)
        self.relay_path.symlink_to(real_socket)
        plain = self.relay_dir / "plain"
        plain.write_text("plain file")
        for path in (self.relay_path, plain):
            with self.subTest(path=path), self.env(GWB_RELAY=str(path)):
                with self.assertRaisesRegex(boot_net.HarnessError, "must be a socket"):
                    boot_net.boot("trial", self.seed, [])

    def test_refuses_symlinked_socket_directory(self):
        self.socket_inode(self.relay_path)
        link = self.root / "linked"
        link.symlink_to(self.relay_dir, target_is_directory=True)
        with self.env(GWB_RELAY=str(link / self.relay_path.name)), self.assertRaises(OSError):
            boot_net.boot("trial", self.seed, [])

    def test_refuses_socket_inside_gwb_dir(self):
        inside = self.store / "private"
        inside.mkdir(0o700)
        path = inside / "api.sock"
        self.socket_inode(path)
        with self.env(GWB_RELAY=str(path)), self.assertRaisesRegex(boot_net.HarnessError, "outside GWB_DIR"):
            boot_net.boot("trial", self.seed, [])

    def test_refuses_permissive_socket_directory(self):
        self.socket_inode(self.relay_path)
        self.relay_dir.chmod(0o750)
        with self.env(GWB_RELAY=str(self.relay_path)), self.assertRaisesRegex(boot_net.HarnessError, "0700"):
            boot_net.boot("trial", self.seed, [])

    def test_refuses_relay_from_wrong_executable(self):
        self.socket_inode(self.relay_path)
        with boot_net.ExitStack() as stack:
            home_fd = boot_net.walk(stack, self.store)
            nginx_fd = os.open(self.image, os.O_RDONLY)
            stack.callback(os.close, nginx_fd)
            fake_client = Mock()
            fake_client.getsockopt.return_value = struct.pack("3i", os.getpid(), os.geteuid(), os.getegid())
            with (patch.object(boot_net, "relay_nginx", return_value=nginx_fd, create=True),
                  patch.object(boot_net.socket, "socket", return_value=fake_client),
                  self.assertRaisesRegex(boot_net.HarnessError, "not the configured nginx")):
                boot_net.relay_forwarding(stack, self.relay_path, home_fd)
            fake_client.connect.assert_called_once()
            self.assertRegex(fake_client.connect.call_args.args[0], r"^/proc/self/fd/\d+$")
            fake_client.getsockopt.assert_called_once_with(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
            fake_client.close.assert_called_once()

    def test_refuses_writable_relay_config_even_with_environment_override(self):
        config = self.root / "relay-nginx.path"
        config.write_text("/usr/bin/nginx\n")
        config.chmod(0o666)
        with (self.env(GWB_NGINX="/usr/bin/nginx"),
              patch.object(boot_net, "__file__", str(self.root / "boot_net.py")),
              boot_net.ExitStack() as stack):
            with self.assertRaisesRegex(boot_net.HarnessError, "relay-nginx.path must be root-owned"):
                boot_net.relay_nginx(stack)

    def test_relay_limits_active_workers_and_releases_slots(self):
        workers = set()
        spawn = Mock(side_effect=(100, 101, 102))
        with (patch.object(boot_net, "RELAY_CONNECTIONS", 2),
              patch.object(boot_net, "connect_nginx") as connect):
            upstream = connect.return_value.__enter__.return_value
            upstream.fileno.return_value = 30
            for _ in range(3):
                boot_net.start_relay(10, 11, workers, spawn, (20, 21))
            self.assertEqual(workers, {100, 101})
            self.assertEqual(connect.call_count, 2)
            spawn.assert_called_with(["/usr/bin/socat", "STDIO", "FD:30"], (30,), (20, 21))
            workers.remove(100)
            boot_net.start_relay(10, 11, workers, spawn, (20, 21))
            self.assertEqual(workers, {101, 102})
            self.assertEqual(connect.call_count, 3)
            workers.remove(101)
            spawn.side_effect = OSError(errno.EAGAIN, "fork unavailable")
            with self.assertRaisesRegex(OSError, "fork unavailable"):
                boot_net.start_relay(10, 11, workers, spawn, (20, 21))
            self.assertEqual(workers, {102})

    def test_guestfwd_helper_applies_timeout_only_to_connect(self):
        with (boot_net.ExitStack() as stack, patch.object(socket, "socket") as make_socket,
              patch.object(socket, "send_fds") as send_fds):
            command, _ = boot_net.guestfwd_handoff(stack)
            _, _, _, code, address = shlex.split(command)
            conn = make_socket.return_value.__enter__.return_value
            conn.reset_mock()
            with patch.object(sys, "argv", ["-c", address]):
                exec(code, {})

        conn.assert_has_calls([call.settimeout(0.2), call.connect("\0" + address),
                               call.setblocking(True), call.recv(1)])
        send_fds.assert_called_once_with(conn, [b"x"], [0, 1])

    def test_guestfwd_helper_exits_with_full_listener_queue(self):
        with boot_net.ExitStack() as stack:
            try:
                command, listen_fd = boot_net.guestfwd_handoff(stack)
                queued = stack.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET))
                listener = stack.enter_context(socket.socket(fileno=os.dup(listen_fd)))
                # On Linux a zero backlog allows one pending connection.
                listener.listen(0)
                queued.settimeout(0.2)
                queued.connect(listener.getsockname())
            except PermissionError as exc:
                self.skipTest(f"Unix socket setup prohibited: {exc}")
            result = subprocess.run(shlex.split(command), capture_output=True, timeout=2)
            self.assertNotEqual(result.returncode, 0)
            self.assertRegex(result.stderr, rb"(?:BlockingIOError|TimeoutError):")

    @unittest.skipUnless(os.path.exists("/usr/bin/socat"), "requires socat")
    def test_relay_socat_uses_connected_fd_from_pinned_procfs_socket(self):
        try:
            socket.socket(socket.AF_UNIX).close()
        except OSError as exc:
            if exc.errno in (errno.EACCES, errno.EPERM):
                self.skipTest(f"Unix sockets prohibited: {exc}")
            raise
        with socket.socket(socket.AF_UNIX) as listener, boot_net.ExitStack() as stack:
            try:
                listener.bind(str(self.relay_path))
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EPERM):
                    self.skipTest(f"Unix socket bind prohibited: {exc}")
                raise
            listener.listen()
            listener.settimeout(3)
            sock_fd = os.open(self.relay_path, os.O_PATH)
            exe_fd = os.open("/proc/self/exe", os.O_PATH)
            stack.callback(os.close, sock_fd)
            stack.callback(os.close, exe_fd)
            self.relay_path.rename(self.relay_dir / "original.sock")
            self.relay_path.write_text("replacement")
            with boot_net.connect_nginx(sock_fd, exe_fd) as upstream, listener.accept()[0] as peer:
                peer.settimeout(3)
                fd = upstream.fileno()
                with subprocess.Popen(["/usr/bin/socat", "STDIO", f"FD:{fd}"],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                      pass_fds=(fd,)) as proc:
                    try:
                        proc.stdin.write(b"ping")
                        proc.stdin.flush()
                        self.assertEqual(peer.recv(4, socket.MSG_WAITALL), b"ping")
                        peer.sendall(b"pong")
                        peer.shutdown(socket.SHUT_WR)
                        self.assertEqual(proc.communicate(timeout=3)[0], b"pong")
                        self.assertEqual(proc.returncode, 0)
                    finally:
                        if proc.poll() is None:
                            proc.kill()

    def test_refuses_both_forwards(self):
        with self.env(GWB_RELAY=str(self.relay_path), GWB_FWD="/proxy.py"):
            with self.assertRaisesRegex(boot_net.HarnessError, "mutually exclusive"):
                boot_net.boot("trial", self.seed, [])

    def test_refuses_relay_without_nic(self):
        with self.env(GWB_RELAY=str(self.relay_path), GWB_NONET="1"):
            with self.assertRaisesRegex(boot_net.HarnessError, "requires a network device"):
                boot_net.boot("trial", self.seed, [])

    def test_refuses_invalid_memory(self):
        with self.env(GWB_MEM_MIB="3072M"), self.assertRaisesRegex(boot_net.HarnessError, "GWB_MEM_MIB"):
            boot_net.boot("trial", self.seed, [])

    def test_fat_archive_validation_rejects_nested_and_large_files(self):
        with boot_net.ExitStack() as stack:
            fd = boot_net.walk(stack, self.store)
            run = boot_net.Run(self.store, fd, stack)
            for name, size in (("sub/steps.txt", 1), ("steps.txt", 5)):
                with self.subTest(name=name, size=size):
                    archive = run.anonymous()
                    with os.fdopen(os.dup(archive), "wb") as stream, tarfile.open(fileobj=stream, mode="w") as tar:
                        entry = tarfile.TarInfo(name)
                        entry.size = size
                        tar.addfile(entry, io.BytesIO(b"x" * size))
                    with patch.object(boot_net, "FAT_FILE_BYTES", 4):
                        with self.assertRaisesRegex(boot_net.HarnessError, "unsafe FAT output member"):
                            boot_net.extract_output(run, archive, fat=True)
            self.assertEqual(list((self.store / "out").iterdir()), [])

    def fat_image(self, files):
        image = self.root / "fat.img"
        with image.open("wb") as disk:
            disk.truncate(4 << 20)
        subprocess.run(["/usr/bin/mkfs.vfat", str(image)], check=True, capture_output=True)
        for name, contents in files.items():
            source = self.root / name
            source.write_bytes(contents)
            subprocess.run(["/usr/bin/mcopy", "-i", str(image), str(source), f"::{name}"], check=True)
        return image

    def test_fat_archive_extracts_anonymous_image_with_bwrap(self):
        for tool in ("bwrap", "mkfs.vfat", "mcopy"):
            if not Path(f"/usr/bin/{tool}").exists():
                self.skipTest(f"/usr/bin/{tool} is missing")

        files = {"steps.txt": b"one step\n", "trace.bin": bytes(range(256))}
        image = self.fat_image(files)
        with boot_net.ExitStack() as stack:
            fd = boot_net.walk(stack, self.store)
            run = boot_net.Run(self.store, fd, stack)
            disk = run.stage(image)
            self.assertEqual(os.fstat(disk).st_nlink, 0)
            try:
                # The image exceeds the archive limit even though its files fit.
                with patch.multiple(boot_net, FAT_FILE_BYTES=4096, FAT_OUTPUT_BYTES=8192, MAX_OUTPUT_MEMBERS=16):
                    archive = boot_net.fat_archive(run, disk)
                    self.assertEqual(boot_net.extract_output(run, archive, fat=True), sorted(files))
            except boot_net.HarnessError as exc:
                log = self.store / "fat-extraction.log"
                if not log.exists():
                    raise
                reason = log.read_text(encoding="utf-8").strip()
                if reason.startswith((
                    "bwrap: No permissions to create a new namespace, likely because the kernel "
                    "does not allow non-privileged user namespaces.",
                    "bwrap: Creating new namespace failed, likely because the kernel does not "
                    "support user namespaces.",
                    "bwrap: loopback: Failed to create NETLINK_ROUTE socket: Operation not permitted",
                )):
                    self.skipTest(reason)
                self.fail(f"{exc}: {reason}")
        self.assertEqual({path.name: path.read_bytes() for path in (self.store / "out").iterdir()}, files)

    @unittest.skipUnless(all(os.path.exists(f"/usr/bin/{x}") for x in ("mkfs.vfat", "mcopy")),
                         "requires offline disk-building tools")
    def test_fat_unpack_writes_archive_to_anonymous_stdout(self):
        contents = b"one step\x00\n"
        image = self.fat_image({"steps.txt": contents})
        with boot_net.ExitStack() as stack:
            fd = boot_net.walk(stack, self.store)
            run = boot_net.Run(self.store, fd, stack)
            archive = run.anonymous()
            self.assertEqual(os.fstat(archive).st_nlink, 0)
            # The real-bwrap test covers the mount namespace and host policy.
            result = subprocess.run(
                ["/usr/bin/bash", "--noprofile", "--norc", "-c", boot_net.FAT_UNPACK,
                 "unpack", "4096", "8192", "10", str(image), "8192"],
                cwd=self.store, env=boot_net.TOOL_ENV, stdout=archive,
                stderr=subprocess.PIPE, timeout=10,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(boot_net.extract_output(run, archive, fat=True), ["steps.txt"])
        self.assertEqual((self.store / "out" / "steps.txt").read_bytes(), contents)

    @unittest.skipUnless(all(os.path.exists(f"/usr/bin/{x}") for x in ("mkfs.vfat", "mcopy")),
                         "requires offline disk-building tools")
    def test_fat_unpack_skips_oversized_file_and_preserves_small_files(self):
        image = self.fat_image({"a-large": b"x" * 8192, "b-steps.txt": b"steps"})
        result = subprocess.run(
            ["/usr/bin/bash", "--noprofile", "--norc", "-c", boot_net.FAT_UNPACK,
             "unpack", "4096", "8192", "10", str(image), "8192"],
            cwd=self.store, env=boot_net.TOOL_ENV, capture_output=True, check=True,
        )
        self.assertIn(b"skipped oversized FAT file a-large\n", result.stderr)
        self.assertFalse((self.store / "a-large").exists())
        with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as archive:
            self.assertEqual(archive.getnames(), ["b-steps.txt"])
            self.assertEqual(archive.extractfile("b-steps.txt").read(), b"steps")

    def test_records_staged_batch_media_and_relay(self):
        image_sha = hashlib.sha256(self.image.read_bytes()).hexdigest()
        self.trusted_allowlist("# approved\n" + image_sha + "\n")
        self.socket_inode(self.relay_path)
        output_template = self.root / "out.img"
        output_template.write_bytes(b"fixture FAT template")

        def overlay(run, base, grow):
            self.assertEqual(os.pread(base, 104, 0), self.image.read_bytes())
            return run.anonymous()

        def run_vm(run, cmd, media, serial, deadline, *, proxy_fds, relay_fds, private):
            self.assertTrue(private)
            self.assertEqual(proxy_fds, ())
            self.assertEqual(cmd[cmd.index("-m") + 1], "3072")
            net = cmd[cmd.index("-netdev") + 1]
            self.assertEqual(net, "user,id=n0,restrict=on,guestfwd=tcp:10.0.2.100:80-cmd:handoff")
            listener, relay_socket, nginx = relay_fds
            self.assertEqual((listener, nginx), (20, 21))
            endpoint = boot_net.fd_path(relay_socket)
            self.assertTrue(stat.S_ISSOCK(os.stat(endpoint).st_mode))
            original = self.relay_path.stat().st_ino
            self.relay_path.rename(self.relay_dir / "original.sock")
            self.relay_path.write_text("replacement")
            self.assertEqual(os.stat(endpoint).st_ino, original)
            self.assertEqual(os.pread(media[2], 100, 0), self.seed.read_bytes())
            self.assertEqual(os.pread(media[3], 100, 0), self.data.read_bytes())
            self.assertEqual(os.pread(media[4], 100, 0), output_template.read_bytes())
            return 0

        def fat_archive(run, fd):
            archive = run.anonymous()
            content = b"one step\n"
            with os.fdopen(os.dup(archive), "wb") as stream, tarfile.open(fileobj=stream, mode="w") as tar:
                info = tarfile.TarInfo("steps.txt")
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content))
            return archive

        with (self.image_env(image_sha, GWB_RELAY=str(self.relay_path), GWB_MEM_MIB="3072",
                             GWB_FAT_OUTPUT=str(output_template)),
              patch.object(boot_net, "overlay", side_effect=overlay),
              patch.object(boot_net, "relay_nginx", return_value=21),
              patch.object(boot_net, "connect_nginx"),
              patch.object(boot_net, "guestfwd_handoff", return_value=("handoff", 20)),
              patch.object(boot_net, "run_vm", side_effect=run_vm),
              patch.object(boot_net, "fat_archive", side_effect=fat_archive)):
            self.assertEqual(boot_net.boot("trial", None, []), 0)

        run_dir = self.store / "runs" / "trial"
        record = (run_dir / "provenance.txt").read_text()
        self.assertIn(f"base 'installed.qcow2' sha256 {image_sha}\n", record)
        self.assertIn(f"relay directory {str(self.relay_dir)!r} mode 0700 uid {os.geteuid()}\n", record)
        self.assertIn("memory 3072 MiB\n", record)
        self.assertIn(f"seed.iso sha256 {hashlib.sha256(self.seed.read_bytes()).hexdigest()}\n", record)
        self.assertIn(f"data.img sha256 {hashlib.sha256(self.data.read_bytes()).hexdigest()}\n", record)
        self.assertIn(f"initial FAT out.img sha256 {hashlib.sha256(output_template.read_bytes()).hexdigest()}\n", record)
        self.assertEqual((run_dir / "out" / "steps.txt").read_bytes(), b"one step\n")
