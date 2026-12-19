# Existing tool: nginx stream with ssl_preread (https://nginx.org): it logs SNI and bytes, but cannot refuse a name whose address turns out private after resolving, which this proxy must.
"""The only way out of the VM for the codex-daemon measurement (row 22): QEMU spawns this once per guest TCP
connection to 10.0.2.100:443 (guestfwd ...-cmd:), with the connection as stdin/stdout. Port 443 only: no plaintext.

  python3 -I proxy.py <log file> <deny file>

It reads the TLS SNI from the ClientHello, refuses anything that is not a plain DNS name, resolves it on the host
(IPv4 only), refuses unless EVERY address is globally routable and outside every network in the deny file (this
host's own subnets and its public address, written before the run; no such file, or no global address in it, refuses
everything), connects to that checked address (no second lookup), forwards the bytes unchanged in both directions and
appends one JSON line: time, name, address, bytes each way, seconds, outcome. It never terminates or decrypts TLS.
It writes nothing to stdout or stderr except the forwarded stream: in a guestfwd child both go to the guest.
Limits: SLOTS connections at once; CAP_ALL bytes in total, taken CHUNK at a time under a lock before the bytes move
(a killed process keeps its unused chunk: the budget errs low); STALL seconds for any send that makes no progress;
IDLE seconds without traffic; LIFE seconds per connection; and it ends when its parent (QEMU) is gone."""
import fcntl
import ipaddress
import json
import os
import re
import select
import socket
import sys
import time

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


def denied_networks(path):
    """the networks to refuse, or None (refuse everything) if the file is missing or names no global address"""
    try:
        nets = [ipaddress.ip_network(x.strip(), strict=False) for x in open(path) if x.strip()]
    except (OSError, ValueError):
        return None
    return nets if any(n.network_address.is_global for n in nets) else None


def checked_address(name, port, deny, resolve=None):
    """the address to connect to, or (None, reason); refuses IP literals, any non-global answer and any denied one"""
    if deny is None:
        return None, "no deny list"
    if not name or not NAME.match(name.lower()):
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


def budget(log, delta):
    """add delta bytes to the shared total under a lock; refuses (False) a positive delta past CAP_ALL"""
    fd = os.open(f"{log}.budget", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        cur = int(os.pread(fd, 32, 0) or b"0")
        if delta > 0 and cur + delta > CAP_ALL:
            return False
        os.ftruncate(fd, 0)
        os.pwrite(fd, str(cur + delta).encode(), 0)
        return True
    finally:
        os.close(fd)


def take_slot(log):
    for i in range(SLOTS):
        f = open(f"{log}.slot{i}", "a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except BlockingIOError:
            f.close()
    return None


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


def pump(gin, gout, s, log, first, have, parent):
    """forward both ways; have = bytes of budget already held. Returns (up, down, outcome, unused budget)"""
    up, down, t0 = 0, 0, time.monotonic()
    last = t0
    for fd in (gin, gout, s.fileno()):
        os.set_blocking(fd, False)
    pending = [(s.fileno(), first)]
    while True:
        for fd, data in pending:
            while up + down + len(data) > have:
                if not budget(log, CHUNK):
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
        if os.getppid() != parent:
            return up, down, "parent gone", have - up - down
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


def main():
    sys.stderr = open(os.devnull, "w")   # stderr goes to the guest: never let a traceback out
    log, deny = sys.argv[1], denied_networks(sys.argv[2])
    parent = os.getppid()
    t0, rec = time.time(), {"t": round(time.time())}
    gin, gout = sys.stdin.fileno(), sys.stdout.fileno()
    slot, unused = take_slot(log), 0
    try:
        if slot is None:
            rec["outcome"] = "no free slot"
        else:
            name, first = first_bytes(gin)
            rec["name"] = name
            addr, why = checked_address(name, 443, deny)
            rec["outcome"] = why
            if addr:
                rec["addr"] = addr
                s = socket.create_connection((addr, 443), timeout=10)
                rec["up"], rec["down"], rec["outcome"], unused = pump(gin, gout, s, log, first, 0, parent)
                s.close()
    except Exception as e:   # noqa: BLE001 - one line in the log, nothing to the guest
        rec["outcome"] = f"error {type(e).__name__}"
    if unused:
        budget(log, -unused)
    rec["s"] = round(time.time() - t0, 1)
    fd = os.open(log, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    os.write(fd, (json.dumps(rec) + "\n").encode())
    os.close(fd)


if __name__ == "__main__":
    main()
