# Existing tool: nginx stream with ssl_preread (https://nginx.org): it logs SNI and bytes, but cannot refuse a name whose address turns out private after resolving, which this proxy must.
"""The only way out of the VM: QEMU spawns this once per guest TCP
connection to 10.0.2.100:443 (guestfwd ...-cmd:), with the connection as stdin/stdout. Port 443 only: no plaintext.

  python3 -I proxy.py <log file> <deny file>

Boot prepares the log, budget and a deny snapshot. Each proxy opens the three
once at startup. The launcher passes descriptors to unnamed files via procfs,
so no connection opens the original deny file or a mutable path in GWB_DIR.

It reads the TLS SNI from the ClientHello, refuses anything that is not a plain DNS name, resolves it on the host
(IPv4 only), refuses unless EVERY address is globally routable and outside every network in the deny file (this
host's own subnets and its public address, written before the run; no such file, or no global IPv4 address in it, refuses
everything), connects to that checked address (no second lookup), forwards the bytes unchanged in both directions and
appends one JSON line: time, name, address, bytes each way, seconds, outcome. It never terminates or decrypts TLS.
It writes nothing to stdout or stderr except the forwarded stream: in a guestfwd child both go to the guest.
Limits: SLOTS connections at once; CAP_ALL bytes in total, taken CHUNK at a time under a lock before the bytes move
(a killed process keeps its unused chunk: the budget errs low); STALL seconds for any send that makes no progress;
IDLE seconds without traffic; LIFE seconds per connection; and it ends when QEMU or its timeout supervisor is gone."""
import sys

if not sys.flags.isolated:
    sys.exit(1)

import errno
import fcntl
import ipaddress
import json
import os
import re
import select
import socket
import stat
import time
from contextlib import ExitStack, contextmanager

SLOTS, CAP_ALL, CHUNK, STALL, IDLE, LIFE = 16, 5 << 30, 64 << 20, 30, 300, 7200
NAME = re.compile(r"^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$")


def read_exact(fd, n):
    b = b""
    while len(b) < n:
        r, _, _ = select.select([fd], [], [], 15)
        if not r:
            raise ValueError("guest too slow")
        c = os.read(fd, n - len(b))
        if not c:
            raise ValueError("guest closed early")
        b += c
    return b


def sni(hello):
    """the host_name in a TLS ClientHello record (bytes from the record header on), or None"""
    if len(hello) < 9 or hello[0] != 22 or hello[5] != 1:
        return None
    p = 9 + 2 + 32                                   # handshake header, legacy version, random
    p += 1 + hello[p]                                # session id
    p += 2 + int.from_bytes(hello[p:p + 2], "big")   # cipher suites
    p += 1 + hello[p]                                # compression methods
    end = p + 2 + int.from_bytes(hello[p:p + 2], "big")
    p += 2
    while p + 4 <= min(end, len(hello)):
        typ, ln = int.from_bytes(hello[p:p + 2], "big"), int.from_bytes(hello[p + 2:p + 4], "big")
        body = hello[p + 4:p + 4 + ln]
        if typ == 0 and len(body) >= 5 and body[2] == 0:
            n = int.from_bytes(body[3:5], "big")
            return body[5:5 + n].decode("ascii", "replace")
        p += 4 + ln
    return None


def first_bytes(fd):
    """(name or None, the bytes already read, which go on unchanged)"""
    head = read_exact(fd, 5)
    ln = int.from_bytes(head[3:5], "big")
    if head[0] != 22 or ln > 16384:
        return None, head
    rec = head + read_exact(fd, ln)
    return sni(rec), rec


@contextmanager
def open_file(path, flags, runtime=False):
    """Open a pre-existing regular file and keep its descriptor for the connection."""
    if runtime:
        if not re.fullmatch(r"/proc/[1-9][0-9]*/fd/[0-9]+", path):
            raise ValueError("invalid runtime descriptor path")
        fd = os.open(path, flags)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 0:
                raise ValueError("expected an unnamed runtime file")
            yield fd
        finally:
            os.close(fd)
        return

    with ExitStack() as stack:
        parts = os.path.abspath(path).split("/")[1:]
        parent = os.open("/", os.O_DIRECTORY)
        stack.callback(os.close, parent)
        for part in parts[:-1]:
            parent = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            stack.callback(os.close, parent)
        name = parts[-1]
        before = os.lstat(name, dir_fd=parent)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("expected a regular file")
        fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        stack.callback(os.close, fd)

        def verify():
            current = os.lstat(name, dir_fd=parent)
            if (not stat.S_ISREG(current.st_mode) or current.st_nlink != 1
                    or not os.path.samestat(before, current) or not os.path.samestat(current, os.fstat(fd))):
                raise ValueError("proxy file was replaced")

        verify()
        try:
            yield fd
        finally:
            verify()


def denied_networks(path, runtime=False):
    """Read the deny snapshot once; unusable lists deny all destinations."""
    try:
        with open_file(path, os.O_RDONLY, runtime) as fd, os.fdopen(os.dup(fd), encoding="ascii") as stream:
            nets = [ipaddress.ip_network(line.strip(), strict=False) for line in stream if line.strip()]
    except (OSError, ValueError):
        return None
    valid = any(net.version == 4 and net.network_address.is_global and not net.network_address.is_multicast
                for net in nets)
    return nets if valid else None


def checked_address(name, port, deny, resolve=None):
    """the address to connect to, or (None, reason); refuses IP literals, any non-global answer and any denied one"""
    if deny is None:
        return None, "no deny list"
    if not name or not NAME.fullmatch(name.lower()):
        return None, "not a DNS name"
    try:
        ipaddress.ip_address(name)
        return None, "IP literal"
    except ValueError:
        pass
    try:
        addrs = [a[4][0] for a in (resolve or socket.getaddrinfo)(name, port, socket.AF_INET, socket.SOCK_STREAM)]
    except OSError:
        return None, "no address"
    if not addrs:
        return None, "no address"
    if not all(ipaddress.ip_address(a).is_global and not ipaddress.ip_address(a).is_multicast for a in addrs):
        return None, "non-global address"
    if any(ipaddress.ip_address(a) in n for a in addrs for n in deny):
        return None, "denied address"
    return addrs[0], "ok"


def budget(fd, delta):
    """add delta bytes to the shared total under a lock; refuses (False) a positive delta past CAP_ALL"""
    fcntl.flock(fd, fcntl.LOCK_EX)
    try:
        raw = os.pread(fd, 11, 0)
        if len(raw) != 10 or not raw.isdigit():
            raise ValueError("invalid network budget")
        cur = int(raw)
        if cur > CAP_ALL or cur + delta < 0:
            raise ValueError("invalid network budget total")
        if cur + delta > CAP_ALL:
            return False
        if os.pwrite(fd, f"{cur + delta:010d}".encode(), 0) != 10:
            raise OSError("short network budget write")
        return True
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)


def take_slot(fd):
    # Byte-range locks are per process and independent of the budget's flock.
    # Keep the budget descriptor open until the connection is finished.
    for i in range(SLOTS):
        try:
            fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB, 1, i, os.SEEK_SET)
            return True
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN):
                raise
    return False


def send_all(fd, data, deadline_s):
    """write all of data to a non-blocking fd; TimeoutError if it makes no progress for deadline_s"""
    view = memoryview(data)
    while view:
        _, w, _ = select.select([], [fd], [], deadline_s)
        if not w:
            raise TimeoutError("peer stopped reading")
        try:
            view = view[os.write(fd, view):]
        except BlockingIOError:
            pass


def process_stat(pid):
    with open(f"/proc/{pid}/stat", "rb") as stream:
        fields = stream.read().rsplit(b")", 1)[1].split()
    return int(fields[1]), int(fields[19])  # parent PID and process start time


def check_parent(supervisor=None):
    parent = os.getppid()
    if supervisor is None:
        return lambda: os.getppid() == parent
    if not re.fullmatch(r"[1-9][0-9]*:[0-9]+:[1-9][0-9]*:[0-9]+", supervisor):
        raise ValueError("invalid timeout supervisor identity")
    reaper, reaper_start, timeout, timeout_start = map(int, supervisor.split(":"))

    def alive():
        if os.getppid() != parent:
            return False
        try:
            grandparent, _ = process_stat(parent)
            # A direct worker has QEMU as parent. The launcher adopts a
            # detached worker as soon as libslirp's intermediate child exits.
            if grandparent != (timeout if parent == reaper else reaper):
                return False
            return (process_stat(reaper) == (timeout, reaper_start)
                    and process_stat(timeout)[1] == timeout_start)
        except (OSError, ValueError, IndexError):
            return False

    for _ in range(10):
        parent = os.getppid()
        if alive():
            return alive
        # A detached worker can start just before its original parent exits.
        time.sleep(0.01)
    raise ValueError("unexpected timeout supervisor")


def pump(gin, gout, s, budget_fd, first, have, parent_alive):
    """forward both ways; have = bytes of budget already held. Returns (up, down, outcome, unused budget)"""
    up, down, t0 = 0, 0, time.monotonic()
    last = t0
    for fd in (gin, gout, s.fileno()):
        os.set_blocking(fd, False)
    pending = [(s.fileno(), first)]
    while True:
        if not parent_alive():
            return up, down, "parent gone", have - up - down
        for fd, data in pending:
            while up + down + len(data) > have:
                if not budget(budget_fd, CHUNK):
                    return up, down, "total cap reached", have - up - down
                have += CHUNK
            send_all(fd, data, STALL)
            if fd == s.fileno():
                up += len(data)
            else:
                down += len(data)
        pending = []
        now = time.monotonic()
        if now - last > IDLE:
            return up, down, "idle", have - up - down
        if now - t0 > LIFE:
            return up, down, "life", have - up - down
        r, _, _ = select.select([gin, s.fileno()], [], [], 10)
        for x in r:
            try:
                data = os.read(x, 65536)
            except BlockingIOError:
                continue
            if not data:
                return up, down, "closed", have - up - down
            last = time.monotonic()
            pending.append((s.fileno() if x == gin else gout, data))


def connection(log_fd, budget_fd, deny, parent_alive):
    t0, rec = time.time(), {"t": round(time.time())}
    gin, gout = sys.stdin.fileno(), sys.stdout.fileno()
    unused = 0
    rc = 0
    try:
        if deny is None:
            rec["outcome"] = "no deny list"
            rc = 1
        elif not take_slot(budget_fd):
            rec["outcome"] = "no free slot"
        else:
            name, first = first_bytes(gin)
            rec["name"] = name
            addr, why = checked_address(name, 443, deny) if parent_alive() else (None, "parent gone")
            rec["outcome"] = why
            if addr:
                if parent_alive():
                    rec["addr"] = addr
                    with socket.create_connection((addr, 443), timeout=10) as s:
                        rec["up"], rec["down"], rec["outcome"], unused = pump(
                            gin, gout, s, budget_fd, first, 0, parent_alive)
                else:
                    rec["outcome"] = "parent gone"
    except Exception as e:   # noqa: BLE001 - one line in the log, nothing to the guest
        rec["outcome"] = f"error {type(e).__name__}"
    if unused:
        budget(budget_fd, -unused)
    rec["s"] = round(time.time() - t0, 1)
    line = (json.dumps(rec) + "\n").encode()
    if os.write(log_fd, line) != len(line):
        raise OSError("short proxy log write")
    return rc


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    runtime = len(args) == 5 and args[2] == "--runtime-budget"
    if len(args) != 2 and not runtime:
        return 2
    log, deny_path = args[:2]
    budget_path = args[3] if runtime else f"{log}.budget"
    try:
        parent_alive = check_parent(args[4] if runtime else None)
        with open_file(log, os.O_WRONLY | os.O_APPEND, runtime) as log_fd:
            with open_file(budget_path, os.O_RDWR, runtime) as budget_fd:
                budget(budget_fd, 0)
                return connection(log_fd, budget_fd, denied_networks(deny_path, runtime), parent_alive)
    except (OSError, ValueError):
        # Both stderr and stdout go to the guest under guestfwd.
        return 1


if __name__ == "__main__":
    sys.exit(main())
