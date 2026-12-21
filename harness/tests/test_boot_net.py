import hashlib
import importlib.util
import io
import os
from pathlib import Path
import stat
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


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

    def test_records_staged_batch_media_and_relay(self):
        image_sha = hashlib.sha256(self.image.read_bytes()).hexdigest()
        self.trusted_allowlist("# approved\n" + image_sha + "\n")
        self.socket_inode(self.relay_path)
        output_template = self.root / "out.img"
        output_template.write_bytes(b"fixture FAT template")

        def overlay(run, base, grow):
            self.assertEqual(os.pread(base, 104, 0), self.image.read_bytes())
            return run.anonymous()

        def run_vm(run, cmd, media, serial, deadline, *, proxy_fds, private):
            self.assertTrue(private)
            self.assertEqual(proxy_fds, ())
            self.assertEqual(cmd[cmd.index("-m") + 1], "3072")
            net = cmd[cmd.index("-netdev") + 1]
            prefix = "user,id=n0,restrict=on,guestfwd=tcp:10.0.2.100:80-cmd:/usr/bin/socat STDIO UNIX-CONNECT:"
            self.assertTrue(net.startswith(prefix))
            endpoint = net.removeprefix(prefix)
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
