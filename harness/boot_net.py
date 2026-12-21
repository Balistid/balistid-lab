# Existing tool: virt-install --cloud-init needs libvirt. This harness uses QEMU directly.
"""Boot one NoCloud guest and collect its tar output.

    python3 -I boot_net.py <run name> <guest script> [extra data disk files ...]

GWB_DIR holds img/ and runs/. The guest runs /run/gwb/gwb.sh and writes a
tar stream to the disk with serial gwbout. GWB_FWD names the installed sibling
proxy.py and enables forwarding with the networks from GWB_DENY. See RELAY.md
for the optional pre-installed image, batch media and Unix socket relay.
"""

import sys

if not sys.flags.isolated:
    sys.exit("boot refused: launch with python3 -I")

import errno
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import select
import shlex
import shutil
import signal
import socket
import stat
import struct
import subprocess
import tarfile
import time
from contextlib import ExitStack, contextmanager


IMG_NAME = "Arch-Linux-x86_64-cloudimg.qcow2"
IMG_SHA = "5f4797b16fa8a3eb8a0fcb1bb14ba779e5f229122a23c605715ad43a4d57f361"
SECONDS = 2400
KILL_AFTER = 5
OUT_DISK_BYTES = 1 << 30
FREE_SPACE_RESERVE = 2 << 30
MAX_OUTPUT_BYTES = 128 << 20
MAX_OUTPUT_MEMBERS = 32_000
MAX_ALLOWLIST_BYTES = 64 << 10
SERIAL_BYTES = 100 << 20
SERIAL_LIMIT_RC = 125
RELAY_CONNECTIONS = 8
FAT_FILE_BYTES = 64 << 20
FAT_OUTPUT_BYTES = 300 << 20
FICLONE = getattr(fcntl, "FICLONE", 0x40049409)
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
READ_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
CREATE_FLAGS = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
TOOL_ENV = {"PATH": "/usr/bin", "HOME": "/", "MTOOLSRC": "/dev/null", "LC_ALL": "C"}


class HarnessError(ValueError):
    pass


def identity(st):
    return st.st_dev, st.st_ino


def version(st):
    return identity(st), st.st_size, st.st_mtime_ns, st.st_ctime_ns


def checked(parent, name, fd, is_type):
    st = os.lstat(name, dir_fd=parent)
    if not is_type(st.st_mode) or identity(st) != identity(os.fstat(fd)):
        raise HarnessError(f"path was replaced or has the wrong type: {name!r}")
    if is_type is stat.S_ISREG and st.st_nlink != 1:
        raise HarnessError(f"hard-linked file: {name!r}")
    return st


@contextmanager
def directory(parent, name, *, fresh=False):
    if fresh:
        os.mkdir(name, 0o700, dir_fd=parent)
    before = os.lstat(name, dir_fd=parent)
    fd = os.open(name, DIR_FLAGS, dir_fd=parent)
    try:
        if identity(checked(parent, name, fd, stat.S_ISDIR)) != identity(before):
            raise HarnessError(f"directory was replaced: {name!r}")
        yield fd
    finally:
        try:
            checked(parent, name, fd, stat.S_ISDIR)
        finally:
            os.close(fd)


def walk(stack, path, *, excluded=None):
    """Keep ancestors open and check their links again before closing them."""
    fd = None
    for name in Path(os.path.abspath(path)).parts:
        fd = stack.enter_context(directory(fd, name))
        if excluded is not None and identity(os.fstat(fd)) == excluded:
            raise HarnessError("relay socket directory must be outside GWB_DIR")
    return fd


@contextmanager
def regular(parent, name, *, create=False):
    before = None if create else os.lstat(name, dir_fd=parent)
    if before is not None and not stat.S_ISREG(before.st_mode):
        raise HarnessError(f"expected a regular file: {name!r}")
    fd = os.open(name, CREATE_FLAGS if create else READ_FLAGS, 0o600, dir_fd=parent)
    try:
        st = checked(parent, name, fd, stat.S_ISREG)
        if before is not None and identity(st) != identity(before):
            raise HarnessError(f"file was replaced: {name!r}")
        yield fd
    finally:
        try:
            checked(parent, name, fd, stat.S_ISREG)
        finally:
            os.close(fd)


def fd_path(fd):
    return f"/proc/self/fd/{fd}"


def digest(fd):
    h = hashlib.sha256()
    offset = 0
    while block := os.pread(fd, 1 << 20, offset):
        h.update(block)
        offset += len(block)
    return h.hexdigest()


def write_bytes(fd, data):
    with os.fdopen(os.dup(fd), "wb") as stream:
        stream.write(data)


def copy_disk(src, dst):
    """Copy by descriptor, leaving holes sparse even for the 1 GiB output disk."""
    os.ftruncate(dst, 0)
    try:
        fcntl.ioctl(dst, FICLONE, src)
        return
    except OSError as exc:
        if exc.errno not in (errno.EXDEV, errno.ENOTTY, errno.EOPNOTSUPP, errno.EINVAL, errno.ENOSYS):
            raise
    size = os.fstat(src).st_size
    os.ftruncate(dst, size)
    offset = 0
    with os.fdopen(os.dup(dst), "r+b") as output:
        while offset < size:
            block = os.pread(src, min(1 << 20, size - offset), offset)
            if not block:
                raise HarnessError("input became shorter while copying")
            if block.strip(b"\0"):
                output.seek(offset)
                output.write(block)
            offset += len(block)


def check_free_space(run_fd, base_size):
    fs = os.fstatvfs(run_fd)
    available = fs.f_bavail * fs.f_frsize
    required = base_size + OUT_DISK_BYTES + FREE_SPACE_RESERVE
    if available < required:
        raise HarnessError(f"insufficient space in run filesystem: {available} bytes free, {required} required")


class Run:
    """Use unnamed inodes for runtime I/O and exclusive files for the run record.

    A descriptor to a named file alone would stop a path swap but would still
    allow in-place edits. The runtime disks and network state have no directory
    entry for a writer in GWB_DIR to reopen. The named copies are checked
    throughout the run and never reopened by QEMU or its proxy.
    """

    def __init__(self, path, fd, stack):
        self.path, self.fd, self.stack = path, fd, stack
        self.records = {}
        self.out = self.stack.enter_context(directory(fd, "out", fresh=True))

    def anonymous(self):
        fd = os.open(".", os.O_TMPFILE | os.O_EXCL | os.O_RDWR, 0o600, dir_fd=self.fd)
        self.stack.callback(os.close, fd)
        return fd

    def record(self, name, src=None, sha256=None):
        dst = self.stack.enter_context(regular(self.fd, name, create=True))
        if src is not None:
            copy_disk(src, dst)
        self.records[name] = dst, version(checked(self.fd, name, dst, stat.S_ISREG))
        if sha256 is not None and digest(dst) != sha256:
            raise HarnessError(f"run copy differs from the runtime copy: {name!r}")
        return dst

    def publish(self, name, src):
        self.verify()
        dst, _ = self.records[name]
        copy_disk(src, dst)
        self.records[name] = dst, version(checked(self.fd, name, dst, stat.S_ISREG))

    def verify(self):
        for parent in reversed(self.path.parents):
            if not stat.S_ISDIR(parent.lstat().st_mode):
                raise HarnessError(f"run ancestor is not a directory: {str(parent)!r}")
        if identity(self.path.lstat()) != identity(os.fstat(self.fd)):
            raise HarnessError("run directory was replaced")
        checked(self.fd, "out", self.out, stat.S_ISDIR)
        for name, (fd, expected) in self.records.items():
            if version(checked(self.fd, name, fd, stat.S_ISREG)) != expected:
                raise HarnessError(f"run file changed: {name!r}")

    def stage(self, source, *, base_image=False, max_bytes=None):
        dst = self.anonymous()
        with ExitStack() as stack:
            parent = walk(stack, source.parent)
            src = stack.enter_context(regular(parent, source.name))
            st = os.fstat(src)
            before = version(st)
            if max_bytes is not None and st.st_size > max_bytes:
                raise HarnessError(f"input exceeds the disk size limit: {source.name!r}")
            if base_image:
                check_free_space(self.fd, st.st_size)
            copy_disk(src, dst)
            if version(os.fstat(src)) != before:
                raise HarnessError(f"input changed during staging: {str(source)!r}")
        check_qcow_header(dst, required=base_image)
        return dst


def check_qcow_header(fd, *, required=False):
    """Refuse external dependencies before letting an image tool open an input."""
    header = os.pread(fd, 104, 0)
    if header[:4] != b"QFI\xfb":
        if required:
            raise HarnessError("base image must be qcow2")
        return
    ver = int.from_bytes(header[4:8], "big")
    if ver not in (2, 3) or len(header) < (104 if ver == 3 else 72):
        raise HarnessError("invalid qcow2 header")
    if any(header[8:20]):
        raise HarnessError("qcow2 input has a backing file")
    if ver == 3 and int.from_bytes(header[72:80], "big") & (1 << 2):
        raise HarnessError("qcow2 input has an external data file")


def allowed_image(sha256):
    if not re.fullmatch(r"[a-f0-9]{64}", sha256):
        raise HarnessError("GWB_IMAGE_SHA256 must be a lowercase SHA-256 digest")
    allowlist = Path(os.path.abspath(__file__)).with_name("images.sha256")
    with ExitStack() as stack:
        parent = walk(stack, allowlist.parent)
        fd = stack.enter_context(regular(parent, allowlist.name))
        st = os.fstat(fd)
        if st.st_uid != 0 or st.st_mode & 0o022:
            raise HarnessError("images.sha256 must be root-owned and non-writable by group and others")
        raw = os.pread(fd, MAX_ALLOWLIST_BYTES + 1, 0)
        if len(raw) > MAX_ALLOWLIST_BYTES or version(os.fstat(fd)) != version(st):
            raise HarnessError("images.sha256 is too large or changed while reading")
    hashes = [line.partition("#")[0].strip() for line in raw.decode("ascii").splitlines()]
    if any(value and not re.fullmatch(r"[a-f0-9]{64}", value) for value in hashes):
        raise HarnessError("invalid digest in images.sha256")
    if sha256 not in hashes:
        raise HarnessError("pre-installed image SHA-256 is absent from images.sha256")


def tool(name, *args, fds=(), capture=False):
    result = subprocess.run(
        [f"/usr/bin/{name}", *args], pass_fds=fds, cwd="/", env=TOOL_ENV,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE, text=True,
    )
    if result.returncode:
        raise HarnessError(f"{name} exited {result.returncode}: {result.stderr.strip()}")
    return result.stdout


def overlay(run, base, grow):
    base_info = json.loads(tool("qemu-img", "info", "--output=json", "-f", "qcow2", fd_path(base),
                                fds=(base,), capture=True))
    if any("backing-filename" in key for key in base_info):
        raise HarnessError("base image has a backing file")
    root = run.anonymous()
    size = base_info["virtual-size"] + (grow << 30)
    tool("qemu-img", "create", "-q", "-f", "qcow2", "-u", "-F", "qcow2", "-b", "base.qcow2",
         fd_path(root), str(size), fds=(root,))
    info = json.loads(tool("qemu-img", "info", "--output=json", "-f", "qcow2", fd_path(root),
                           fds=(root,), capture=True))
    if (info["format"] != "qcow2" or info.get("backing-filename") != "base.qcow2"
            or info.get("backing-filename-format") != "qcow2"
            or info["virtual-size"] != size):
        raise HarnessError("overlay backing must be the staged base.qcow2")
    graph = disk_node(fd_path(root), format="qcow2", name="root",
                      backing=disk_node(fd_path(base), format="qcow2", name="base", read_only=True))
    # info checks the on-disk pointer. map also opens the exact descriptor
    # graph QEMU will use, with the base's backing explicitly disabled.
    tool("qemu-img", "map", "--output=json", "json:" + json.dumps(graph),
         fds=(root, base), capture=True)
    return root


OUTPUT_TAR_TYPES = (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE)


class OutputTarInfo(tarfile.TarInfo):
    def _proc_member(self, archive):
        # Reject extension headers before tarfile reads their bodies. PAX
        # headers can carry sparse maps and override sizes and paths.
        if (self.issparse() or self.type not in OUTPUT_TAR_TYPES
                or not self.name or self.size < 0 or (self.isdir() and self.size != 0)):
            raise HarnessError(f"unsafe tar member: {self.name!r}")
        return super()._proc_member(archive)


def extract_output(run, fd, *, fat=False):
    files = []
    directories = {}
    total = 0
    checked(run.fd, "out", run.out, stat.S_ISDIR)
    with os.fdopen(os.dup(fd), "rb") as stream:
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:", tarinfo=OutputTarInfo) as archive:
            for count, member in enumerate(archive, 1):
                if member.type not in OUTPUT_TAR_TYPES or member.issparse():
                    raise HarnessError(f"unsafe tar member: {member.name!r}")
                if count > MAX_OUTPUT_MEMBERS:
                    raise HarnessError("tar member limit exceeded")
                total += member.size
                if total > (FAT_OUTPUT_BYTES if fat else MAX_OUTPUT_BYTES):
                    raise HarnessError("tar output byte limit exceeded")
                if fat and (not member.isreg() or member.size > FAT_FILE_BYTES
                            or not re.fullmatch(r"[a-z0-9][a-zA-Z0-9._-]*", member.name)):
                    raise HarnessError(f"unsafe FAT output member: {member.name!r}")
                parts = PurePosixPath(member.name).parts
                if member.name.startswith("/") or ".." in parts:
                    raise HarnessError(f"unsafe tar member: {member.name!r}")
                if not parts:
                    if member.isdir():
                        continue
                    raise HarnessError(f"empty tar path: {member.name!r}")
                parents = parts if member.isdir() else parts[:-1]
                with ExitStack() as stack:
                    parent = run.out
                    for end, name in enumerate(parents, 1):
                        key = parents[:end]
                        fresh = key not in directories
                        if fresh and len(directories) + len(files) >= MAX_OUTPUT_MEMBERS:
                            raise HarnessError("tar output entry limit exceeded")
                        child = stack.enter_context(directory(parent, name, fresh=fresh))
                        current = identity(os.fstat(child))
                        if directories.setdefault(key, current) != current:
                            raise HarnessError(f"tar directory was replaced: {member.name!r}")
                        parent = child
                    if member.isreg():
                        if len(directories) + len(files) >= MAX_OUTPUT_MEMBERS:
                            raise HarnessError("tar output entry limit exceeded")
                        target = stack.enter_context(regular(parent, parts[-1], create=True))
                        with archive.extractfile(member) as src, os.fdopen(os.dup(target), "wb") as dst:
                            shutil.copyfileobj(src, dst)
                        files.append(parts[-1])
    checked(run.fd, "out", run.out, stat.S_ISDIR)
    if not files:
        raise HarnessError("the output disk holds no archive files")
    return sorted(files)


FAT_UNPACK = """\
set -eo pipefail
/usr/bin/prlimit --fsize="$5" -- /usr/bin/mdir -b -i "$4" '::/' > .fat-list 2>/dev/null
oversize=$((128 + $(kill -l XFSZ)))
total=0
count=0
while IFS= read -r entry; do
    [[ $entry =~ ^::/([a-z0-9][a-zA-Z0-9._-]*)$ ]] || continue
    file=${BASH_REMATCH[1]}
    (( ++count <= $3 )) || exit 1
    if { /usr/bin/prlimit --core=0 --fsize="$1" -- /usr/bin/mcopy -o -i "$4" "$entry" .fat-current; } 2>/dev/null; then
        size=$(/usr/bin/stat -c %s -- .fat-current)
        (( (total += size) <= $2 )) || exit 1
        /usr/bin/mv -T -- .fat-current "$file"
        printf '%s\\0' "$file" >> .fat-files
    else
        status=$?
        (( status == oversize )) || exit "$status"
        printf 'skipped oversized FAT file %s\\n' "$file" >&2
    fi
done < .fat-list
if [[ -s .fat-files ]]; then
    # Tar stats fd 1, which AppArmor can deny for a file outside the box.
    # Give tar a local pipe and copy to the inherited fd without stat'ing it.
    /usr/bin/tar --format=ustar -c -f - --null -T .fat-files 2>/dev/null |
        /usr/bin/dd bs=64K status=none
fi
"""


def fat_archive(run, fd):
    """Parse guest FAT in a sandbox, then hand a bounded stream to extract_output."""
    archive = run.anonymous()
    skipped = run.anonymous()
    metadata_limit = MAX_OUTPUT_MEMBERS * 1024 + (1 << 20)
    archive_limit = FAT_OUTPUT_BYTES + metadata_limit
    # Reserve room for one in-progress file and for the directory listing.
    scratch_limit = archive_limit + metadata_limit + FAT_FILE_BYTES
    # Bubblewrap 0.11 to 0.13.1 canonicalizes --ro-bind-fd through /proc/self/fd,
    # which has no resolvable pathname for an O_TMPFILE inode. Copy from the
    # descriptor into a read-only mount and allow the copy to exceed the tar
    # size limit during setup. Restore that limit before running the unpacker.
    setup_limit = min(OUT_DISK_BYTES, max(os.fstat(fd).st_size, archive_limit))
    source = os.open(fd_path(fd), os.O_RDONLY)
    try:
        command = [
            "/usr/bin/prlimit", f"--fsize={setup_limit}", "--as=536870912", "--",
            "/usr/bin/bwrap", "--unshare-all", "--clearenv", "--new-session", "--die-with-parent",
            "--setenv", "LC_ALL", "C", "--setenv", "MTOOLSRC", "/dev/null",
            "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
            "--symlink", "usr/lib", "/lib64", "--dev", "/dev",
            "--ro-bind-data", str(source), "/input.img",
            "--size", str(scratch_limit), "--tmpfs", "/box", "--chdir", "/box",
            "/usr/bin/prlimit", f"--fsize={archive_limit}", "--",
            "/usr/bin/bash", "--noprofile", "--norc", "-c", FAT_UNPACK, "unpack",
            str(FAT_FILE_BYTES), str(FAT_OUTPUT_BYTES), str(MAX_OUTPUT_MEMBERS), "/input.img",
            str(metadata_limit),
        ]
        result = subprocess.run(command, cwd="/", env=TOOL_ENV, stdin=subprocess.DEVNULL,
                                stdout=archive, stderr=skipped, timeout=120, pass_fds=(source,))
    except subprocess.TimeoutExpired as exc:
        raise HarnessError("sandboxed FAT extraction timed out") from exc
    finally:
        os.close(source)
        if os.fstat(skipped).st_size:
            run.record("fat-extraction.log", skipped)
    if result.returncode:
        raise HarnessError(f"sandboxed FAT extraction exited {result.returncode}")
    return archive


def disk_node(filename, *, format, name, read_only=False, backing=None):
    node = {"driver": format, "node-name": name,
            "file": {"driver": "file", "filename": filename}, "read-only": read_only}
    if format == "qcow2":
        node["backing"] = backing
    return node


def vm_command(accel, nonet, forward, media, memory_mib=2048):
    cmd = ["/usr/bin/qemu-system-x86_64", "-machine", "q35", "-accel", accel, "-cpu", "max",
           "-smp", "4", "-m", str(memory_mib), "-nodefaults", "-display", "none", "-serial", "stdio", "-no-reboot"]
    if not nonet:
        cmd += ["-netdev", "user,id=n0,restrict=on" + forward,
                "-device", "virtio-net-pci,netdev=n0,romfile="]
    # QEMU interprets /dev/fdset/N internally using -add-fd. It never opens
    # a filesystem pathname or resolves a symlink for these drives.
    for index, (fd, spec) in enumerate(zip(media, (
        ("base", "qcow2", True, None, None),
        ("root", "qcow2", False, "base", ",bootindex=0"),
        ("seed", "raw", True, None, ""),
        ("data", "raw", True, None, ""),
        ("out", "raw", False, None, ",serial=gwbout"),
    )), 1):
        name, format, read_only, backing, device_options = spec
        node = disk_node(f"/dev/fdset/{index}", format=format, name=name, read_only=read_only, backing=backing)
        cmd += ["-add-fd", f"fd={fd},set={index}", "-blockdev", json.dumps(node)]
        if device_options is not None:
            cmd += ["-device", f"virtio-blk-pci,drive={name}{device_options}"]
    return cmd


def connect_nginx(sock_fd, nginx_fd):
    """Connect to the pinned socket and check the listener before sending data."""
    upstream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        upstream.settimeout(0.2)
        upstream.connect(fd_path(sock_fd))
        pid, _, _ = struct.unpack("3i", upstream.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        exe = f"/proc/{pid}/exe"
        if (pid <= 0 or os.readlink(exe) != os.readlink(fd_path(nginx_fd))
                or identity(os.stat(exe)) != identity(os.fstat(nginx_fd))):
            raise HarnessError("relay listener is not the configured nginx executable")
        upstream.setblocking(True)
    except BaseException:
        upstream.close()
        raise
    return upstream


def start_relay(sock_fd, nginx_fd, workers, spawn, streams):
    if len(workers) >= RELAY_CONNECTIONS:
        return
    with connect_nginx(sock_fd, nginx_fd) as upstream:
        fd = upstream.fileno()
        workers.add(spawn(["/usr/bin/socat", "STDIO", f"FD:{fd}"], (fd,), streams))


def supervise_vm(args):
    # Adopt libslirp workers even when they double-fork.
    import ctypes

    def process_stat(pid):
        with open(f"/proc/{pid}/stat", "rb") as stat:
            fields = stat.read().rsplit(b")", 1)[1].split()
        return int(fields[1]), int(fields[19])

    PR_SET_PDEATHSIG = 1
    PR_SET_CHILD_SUBREAPER = 36
    libc = ctypes.CDLL(None, use_errno=True)

    def prctl(option, value):
        if libc.prctl(option, value, 0, 0, 0):
            raise OSError(ctypes.get_errno(), "prctl failed")

    def spawn(cmd, keep, streams=()):
        pid = os.fork()
        if pid:
            return pid
        try:
            prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
            if os.getppid() != launcher:
                os._exit(1)
            signal.signal(signal.SIGTERM, signal.SIG_DFL)
            signal.signal(signal.SIGPIPE, signal.SIG_DFL)
            if streams:
                os.dup2(streams[0], 0)
                os.dup2(streams[1], 1)
                os.dup2(streams[1], 2)
                for fd in streams:
                    os.close(fd)
            for fd in inherited:
                if fd not in keep:
                    os.close(fd)
            for fd in keep:
                os.set_inheritable(fd, True)
            os.execv(cmd[0], cmd)
        finally:
            os._exit(1)

    def handoff(conn):
        # libslirp can start the helper before its intermediate parent exits.
        # The helper waits for this socket to close, keeping its peer PID live.
        pid, uid, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
        if uid != os.geteuid():
            return
        for _ in range(10):
            try:
                if process_stat(pid)[0] in (launcher, qemu):
                    break
            except (OSError, ValueError, IndexError):
                return
            time.sleep(0.01)
        else:
            return
        conn.settimeout(0.1)
        try:
            _, streams, flags, _ = socket.recv_fds(conn, 1, 2)
        except OSError:
            return
        try:
            if len(streams) == 2 and not flags & socket.MSG_CTRUNC:
                if relay_fds:
                    start_relay(relay_socket, nginx, workers, spawn, streams)
                else:
                    spawn(proxy_cmd, proxy_files, streams)
        finally:
            for fd in streams:
                os.close(fd)

    lifetime_arg, media_arg, proxy_arg, relay_arg, *cmd = args
    lifetime = int(lifetime_arg)
    media = tuple(map(int, media_arg.split())) if media_arg else ()
    proxy_fds = tuple(map(int, proxy_arg.split())) if proxy_arg else ()
    relay_fds = tuple(map(int, relay_arg.split())) if relay_arg else ()
    inherited = (lifetime, *media, *proxy_fds, *relay_fds)
    launcher = os.getpid()
    prctl(PR_SET_CHILD_SUBREAPER, 1)
    # Stay alive through timeout's TERM grace period while QEMU handles TERM.
    signal.signal(signal.SIGTERM, lambda *_: None)
    watch = [lifetime]
    workers = set()
    if proxy_fds:
        listen_fd, *proxy_files = proxy_fds
        listener = socket.socket(fileno=listen_fd)
        watch.append(listener)
        proxy, log, deny, budget = (f"/proc/self/fd/{fd}" for fd in proxy_files)
        timeout, start = process_stat(launcher)
        supervisor = f"{launcher}:{start}:{timeout}:{process_stat(timeout)[1]}"
        proxy_cmd = [sys.executable, "-I", proxy, log, deny, "--runtime-budget", budget, supervisor]
    if relay_fds:
        listen_fd, relay_socket, nginx = relay_fds
        listener = socket.socket(fileno=listen_fd)
        watch.append(listener)
        with connect_nginx(relay_socket, nginx):
            pass
    qemu = spawn(cmd, media)
    while True:
        while True:
            pid, status = os.waitpid(-1, os.WNOHANG)
            if pid == qemu:
                rc = os.waitstatus_to_exitcode(status)
                sys.exit(128 - rc if rc < 0 else rc)
            if not pid:
                break
            workers.discard(pid)
        ready, _, _ = select.select(watch, (), (), 0.05)
        if lifetime in ready:  # EOF when boot_net exits, including SIGKILL.
            sys.exit(1)
        if ready:
            conn, _ = listener.accept()
            with conn:
                try:
                    handoff(conn)
                except OSError:
                    if relay_fds:
                        raise

def timeout_command(cmd, seconds, lifetime, media, proxy_fds, relay_fds=()):
    # Reuse the launcher's relay validation and worker code in the supervisor.
    # The installed script lives in the protected harness directory.
    return ["/usr/bin/timeout", "-k", str(KILL_AFTER), str(seconds),
            "/usr/bin/python3", "-I", os.path.abspath(__file__), "--supervise-vm", str(lifetime),
            *(" ".join(map(str, fds)) for fds in (media, proxy_fds, relay_fds)), *cmd]


def run_vm(run, cmd, media, serial, deadline, *, proxy_fds=(), relay_fds=(), private=False):
    run.verify()
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        return 124
    watchdog = deadline + KILL_AFTER + 1
    with ExitStack() as stack:
        read_end, write_end = os.pipe()
        stack.callback(os.close, write_end)
        stack.callback(os.close, read_end)
        proc = stack.enter_context(subprocess.Popen(
            timeout_command(cmd, seconds, read_end, media, proxy_fds, relay_fds),
            cwd="/", env=TOOL_ENV, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT if private else None,
            pass_fds=(*media, *proxy_fds, *relay_fds, read_end), start_new_session=True))
        watch = [proc.stdout]
        try:
            while True:
                run.verify()
                left = watchdog - time.monotonic()
                if left <= 0:
                    return 124
                rc = proc.poll()
                ready, _, _ = select.select(watch, (), (), 0 if rc is not None else min(0.05, left))
                if ready:
                    size = os.fstat(serial).st_size
                    data = os.read(proc.stdout.fileno(), min(65536, SERIAL_BYTES - size + 1))
                    if data:
                        write_bytes(serial, data[:SERIAL_BYTES - size])
                        if size + len(data) > SERIAL_BYTES:
                            print("VM stopped: serial log byte limit exceeded", file=sys.stderr)
                            return SERIAL_LIMIT_RC
                        continue
                    watch.clear()
                if rc is not None:
                    return rc
        finally:
            # Also stop any guestfwd children before publishing the shared log.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


def take_lock(stack, path, deadline):
    """Keep the legacy shared lock, opening an existing lock read-only."""
    parent = walk(stack, path.parent)
    try:
        fd = stack.enter_context(regular(parent, path.name, create=True))
    except FileExistsError:
        fd = stack.enter_context(regular(parent, path.name))
    while time.monotonic() < deadline:
        checked(parent, path.name, fd, stat.S_ISREG)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            checked(parent, path.name, fd, stat.S_ISREG)
            return True
        except BlockingIOError:
            time.sleep(0.1)
    return False


def build_seed(run, name, script):
    with ExitStack() as stack:
        seed_dir = stack.enter_context(directory(run.fd, "seed", fresh=True))
        config = {
            "user-data": b"""#cloud-config
bootcmd:
  - [mkdir, -p, /run/gwb]
  - [mount, -o, ro, /dev/disk/by-label/GWBDATA, /run/gwb]
  - [systemd-run, --no-block, --unit=gwb-probe, /bin/bash, /run/gwb/gwb.sh]
""",
            "meta-data": f"instance-id: {name}\nlocal-hostname: gwb\n".encode(),
        }
        sources = []
        for filename, content in config.items():
            src = run.anonymous()
            write_bytes(src, content)
            visible = stack.enter_context(regular(seed_dir, filename, create=True))
            copy_disk(src, visible)
            sources.append((filename, src))
        seed = run.anonymous()
        tool("genisoimage", "-quiet", "-output", fd_path(seed), "-volid", "cidata", "-joliet", "-rock", "-follow-links",
             "-graft-points", *(f"{filename}={fd_path(src)}" for filename, src in sources),
             fds=(seed, *(src for _, src in sources)))
        guest = run.stage(script)
        visible = stack.enter_context(regular(seed_dir, "gwb.sh", create=True))
        copy_disk(guest, visible)
    return seed, guest


def build_data(run, guest, extras):
    data = run.anonymous()
    payloads = [("gwb.sh", guest)]
    filenames = {"gwb.sh"}
    for source in extras:
        filename = source.name
        if (not filename or re.search(r'[\x00-\x1f<>:"/\\|?*]', filename)
                or filename.endswith((".", " ")) or filename.casefold() in filenames):
            raise HarnessError(f"invalid or duplicate data disk name: {filename!r}")
        filenames.add(filename.casefold())
        payloads.append((filename, run.stage(source)))
    size_kib = 16384 + sum(os.fstat(src).st_size for _, src in payloads[1:]) // 1024 * 2
    os.ftruncate(data, size_kib * 1024)
    tool("mkfs.vfat", "-n", "GWBDATA", fd_path(data), fds=(data,), capture=True)
    for filename, src in payloads:
        tool("mcopy", "-i", fd_path(data), fd_path(src), "::" + filename, fds=(data, src))
    return data, payloads


def build(run, name, script, extras, grow, *, image=None, image_sha=None, seed_iso=None, data_image=None):
    source = image if image is not None else run.path.parent.parent / "img" / IMG_NAME
    base = run.stage(source, base_image=True)
    base_sha = digest(base)
    if base_sha != (image_sha if image is not None else IMG_SHA):
        raise HarnessError("base image sha256 differs")
    run.record("base.qcow2", base, base_sha)

    if seed_iso is None:
        seed, guest = build_seed(run, name, script)
    else:
        seed = run.stage(seed_iso)
        guest = run.stage(script) if script is not None else None
    data, payloads = (run.stage(data_image), []) if data_image is not None else build_data(run, guest, extras)
    root = overlay(run, base, grow)
    provenance = [f"base {source.name!r} sha256 {base_sha}" if image is not None
                  else f"base {IMG_NAME} sha256 {base_sha}"]
    for filename, src in [("root.qcow2", root), ("seed.iso", seed), ("data.img", data)]:
        sha256 = digest(src)
        run.record(filename, src, sha256)
        provenance.append(f"{filename} sha256 {sha256}")
    provenance.extend(f"{filename} sha256 {digest(src)}" for filename, src in payloads)
    return (base, root, seed, data), provenance


def forwarding(run, proxy_path, deny_path):
    installed = Path(os.path.abspath(__file__)).with_name("proxy.py")
    if Path(os.path.abspath(proxy_path)) != installed:
        raise HarnessError("GWB_FWD must name the installed sibling proxy.py")
    proxy = run.stage(installed)
    deny = run.stage(deny_path)
    with os.fdopen(os.dup(deny), encoding="ascii") as stream:
        stream.seek(0)
        nets = [ipaddress.ip_network(line.strip(), strict=False) for line in stream if line.strip()]
    if not any(net.version == 4 and net.network_address.is_global and not net.network_address.is_multicast
               for net in nets):
        raise HarnessError("GWB_DENY must contain a global IPv4 address or network")
    deny_sha = digest(deny)
    run.record("deny.txt", deny, deny_sha)
    log, budget = run.anonymous(), run.anonymous()
    write_bytes(budget, b"0000000000")
    run.record("net.jsonl", log)
    run.record("net.jsonl.budget", budget)
    command, listener = guestfwd_handoff(run.stack)
    provenance = [f"fwd proxy.py sha256 {digest(proxy)}", f"deny sha256 {deny_sha}", f"seconds {SECONDS}"]
    return ",guestfwd=tcp:10.0.2.100:443-cmd:" + command, (listener, proxy, log, deny, budget), provenance


def guestfwd_handoff(stack):
    address = "gwb-" + secrets.token_hex(16)
    listener = stack.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET))
    listener.bind("\0" + address)
    listener.listen()
    # libslirp may close inherited fds. Only hand off the connection's
    # stdio here. The launcher owns and passes all the staged fds itself.
    handoff = """\
import socket
import sys
with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as conn:
    conn.settimeout(0.2)
    conn.connect("\\0" + sys.argv[1])
    conn.setblocking(True)
    socket.send_fds(conn, [b"x"], [0, 1])
    conn.recv(1)
"""
    # Avoid commas in the guestfwd option and shell metacharacters in argv.
    command = shlex.join(["/usr/bin/python3", "-I", "-c",
                          f'exec(bytes.fromhex("{handoff.encode().hex()}"))', address])
    return command, listener.fileno()


def relay_nginx(stack):
    config = Path(os.path.abspath(__file__)).with_name("relay-nginx.path")
    parent = walk(stack, config.parent)
    fd = stack.enter_context(regular(parent, config.name))
    st = os.fstat(fd)
    if st.st_uid != 0 or st.st_mode & 0o022:
        raise HarnessError("relay-nginx.path must be root-owned and non-writable by group and others")
    raw = os.pread(fd, 4097, 0)
    if len(raw) > 4096 or version(os.fstat(fd)) != version(st):
        raise HarnessError("relay-nginx.path is too large or changed while reading")
    value = os.fsdecode(raw).removesuffix("\n")
    path = Path(value)
    if (not path.is_absolute() or ".." in path.parts or str(path) != value
            or any(ord(char) < 32 for char in value)):
        raise HarnessError("relay-nginx.path must contain one canonical absolute executable path")
    parent = walk(stack, path.parent)
    nginx = stack.enter_context(regular(parent, path.name))
    st = os.fstat(nginx)
    if st.st_uid != 0 or st.st_mode & 0o022 or not st.st_mode & 0o111:
        raise HarnessError("configured nginx must be root-owned and non-writable by group and others")
    return nginx


def relay_forwarding(stack, path, home_fd):
    if not path.is_absolute() or ".." in path.parts or not path.name:
        raise HarnessError("relay requires an absolute socket path without parent traversal")
    parent = walk(stack, path.parent, excluded=identity(os.fstat(home_fd)))
    st = os.fstat(parent)
    mode = stat.S_IMODE(st.st_mode)
    if st.st_uid != os.geteuid() or mode != 0o700:
        raise HarnessError("relay socket directory must be owned by the caller and mode 0700")
    before = os.lstat(path.name, dir_fd=parent)
    if not stat.S_ISSOCK(before.st_mode):
        raise HarnessError("relay path must be a socket")
    sock = os.open(path.name, os.O_PATH | os.O_NOFOLLOW, dir_fd=parent)
    stack.callback(os.close, sock)
    if identity(checked(parent, path.name, sock, stat.S_ISSOCK)) != identity(before):
        raise HarnessError("relay socket was replaced")
    nginx = relay_nginx(stack)
    with connect_nginx(sock, nginx):
        pass
    command, listener = guestfwd_handoff(stack)
    forward = ",guestfwd=tcp:10.0.2.100:80-cmd:" + command
    return forward, (listener, sock, nginx), f"relay directory {str(path.parent)!r} mode {mode:04o} uid {st.st_uid}"


def serial_tail(fd):
    data = os.pread(fd, 65536, max(0, os.fstat(fd).st_size - 65536))
    lines = data.decode("utf-8", errors="backslashreplace").removesuffix("\n").split("\n")[-30:]
    return "\n".join("".join(c if c.isprintable() else ascii(c)[1:-1] for c in line) for line in lines)


def boot(name, script, extras):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", name):
        raise HarnessError("invalid run name")
    home = Path(os.path.abspath(os.environ["GWB_DIR"]))
    nonet = os.environ.get("GWB_NONET") == "1"
    fwd = os.environ.get("GWB_FWD")
    relay = os.environ.get("GWB_RELAY")
    deny = os.environ.get("GWB_DENY")
    if fwd and relay:
        raise HarnessError("GWB_FWD and GWB_RELAY are mutually exclusive")
    if fwd and (nonet or not deny):
        raise HarnessError("GWB_FWD requires GWB_DENY and a network device")
    if relay and nonet:
        raise HarnessError("GWB_RELAY requires a network device")
    image = os.environ.get("GWB_IMAGE")
    image_sha = os.environ.get("GWB_IMAGE_SHA256")
    if bool(image) != bool(image_sha):
        raise HarnessError("GWB_IMAGE and GWB_IMAGE_SHA256 must be set together")
    if image:
        allowed_image(image_sha)
    seed_iso = os.environ.get("GWB_SEED_ISO")
    data_image = os.environ.get("GWB_DATA_IMAGE")
    fat_output = os.environ.get("GWB_FAT_OUTPUT")
    if data_image and (not seed_iso or script is not None or extras):
        raise HarnessError("GWB_DATA_IMAGE requires GWB_SEED_ISO and no guest script or extra files")
    if not data_image and script is None:
        raise HarnessError("a guest script or GWB_DATA_IMAGE is required")
    memory_mib = os.environ.get("GWB_MEM_MIB", "2048")
    if not re.fullmatch(r"[0-9]{3,4}", memory_mib) or not 512 <= int(memory_mib) <= 4096:
        raise HarnessError("GWB_MEM_MIB must be an integer from 512 to 4096")
    memory_mib = int(memory_mib)
    grow = int(os.environ.get("GWB_GROW") or "0")
    if grow < 0:
        raise HarnessError("GWB_GROW must be non-negative")
    accel = {"tcg": "tcg,thread=multi", "kvm": "kvm"}[os.environ.get("GWB_ACCEL", "tcg")]
    with ExitStack() as stack:
        home_fd = walk(stack, home)
        forward = ""
        relay_fds = ()
        if relay:
            forward, relay_fds, relay_provenance = relay_forwarding(stack, Path(relay), home_fd)
        try:
            os.mkdir("runs", 0o700, dir_fd=home_fd)
        except FileExistsError:
            pass
        runs = stack.enter_context(directory(home_fd, "runs"))
        fd = stack.enter_context(directory(runs, name, fresh=True))
        run = Run(home / "runs" / name, fd, stack)
        disks, provenance = build(run, name, script, extras, grow, image=Path(image) if image else None,
                                  image_sha=image_sha, seed_iso=Path(seed_iso) if seed_iso else None,
                                  data_image=Path(data_image) if data_image else None)
        provenance.insert(0, f"accel {accel}")
        provenance.append(f"memory {memory_mib} MiB")
        if nonet:
            provenance.append("net none")
        if grow:
            provenance.append(f"grow {grow}G")
        if relay:
            provenance.extend([relay_provenance, f"seconds {SECONDS}"])
        proxy_fds = ()
        if fwd:
            forward, proxy_fds, net_provenance = forwarding(run, fwd, Path(deny))
            provenance.extend(net_provenance)
        if fat_output:
            out = run.stage(Path(fat_output), max_bytes=OUT_DISK_BYTES)
            provenance.append(f"initial FAT out.img sha256 {digest(out)}")
        else:
            out = run.anonymous()
            os.ftruncate(out, OUT_DISK_BYTES)
        serial, prov = run.anonymous(), run.anonymous()
        write_bytes(prov, ("\n".join(provenance) + "\n").encode())
        run.record("provenance.txt", prov)
        run.record("out.img")
        run.record("serial.log")
        deadline = time.monotonic() + SECONDS
        lock = os.environ.get("GWB_LOCK")
        if lock and not take_lock(stack, Path(lock), deadline if forward else time.monotonic() + 3000):
            rc = 124 if forward else 200
            print(f"qemu rc {rc} (lock busy)")
            return rc
        if not forward:
            deadline = time.monotonic() + SECONDS
        base, root, seed, data = disks
        readonly = []
        for src in (base, seed, data):
            fd = os.open(fd_path(src), os.O_RDONLY)
            stack.callback(os.close, fd)
            readonly.append(fd)
        media = (readonly[0], root, readonly[1], readonly[2], out)
        check_free_space(run.fd, os.fstat(base).st_size)
        rc = run_vm(run, vm_command(accel, nonet, forward, media, memory_mib), media, serial, deadline,
                    proxy_fds=proxy_fds, relay_fds=relay_fds, private=bool(relay))
        print("qemu rc", rc)
        run.publish("root.qcow2", disks[1])
        run.publish("serial.log", serial)
        run.publish("out.img", out)
        if fwd:
            _, _, log, _, budget = proxy_fds
            run.publish("net.jsonl", log)
            run.publish("net.jsonl.budget", budget)
        try:
            archive = fat_archive(run, out) if fat_output else out
            extracted = extract_output(run, archive, fat=bool(fat_output))
            print("extracted:", f"{len(extracted)} files" if relay else extracted)
        except (OSError, ValueError, tarfile.TarError) as exc:
            if relay:
                print("no output: extraction failed", file=sys.stderr)
            else:
                print(f"no output: {exc}", file=sys.stderr)
                print(serial_tail(serial))
            return SERIAL_LIMIT_RC if rc == SERIAL_LIMIT_RC else 3
        run.verify()
        return 128 - rc if rc < 0 else rc


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if not args or (len(args) == 1 and not os.environ.get("GWB_DATA_IMAGE")):
        print("usage: boot_net.py <run name> [<guest script> [extra files ...]]", file=sys.stderr)
        return 2
    try:
        return boot(args[0], Path(args[1]) if len(args) > 1 else None, [Path(arg) for arg in args[2:]])
    except (OSError, ValueError, KeyError) as exc:
        print(f"boot refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--supervise-vm"]:
        try:
            sys.exit(supervise_vm(sys.argv[2:]))
        except (OSError, HarnessError) as exc:
            sys.exit(f"VM supervisor stopped: {exc}")
    sys.exit(main())
