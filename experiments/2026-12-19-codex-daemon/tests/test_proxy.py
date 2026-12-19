"""Offline checks of proxy.py (and of the stop time in boot-fwd.patch): a real ClientHello from Python's ssl, the address
and deny checks with a fake resolver, the shared budget under concurrency, the stall deadlines, one whole connection
through main(). No network is used.  python3 -I -m unittest discover -s experiments/2026-12-19-codex-daemon/tests"""
import ast
import datetime
import ipaddress
import json
import multiprocessing
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

H = Path(__file__).resolve().parent.parent / "harness"
sys.path.insert(0, str(H))
import proxy  # noqa: E402

DENY = [ipaddress.ip_network(n) for n in ("81.2.69.7/32", "192.168.1.0/24")]
# boot.py with the opt-in: row 17's boot.py has no GWB_FWD; the lines boot-fwd.patch adds are checked here
PATCH_ADDED = "\n".join(line[1:] for line in (H / "boot-fwd.patch").read_text().splitlines()
                        if line.startswith("+") and not line.startswith("+++"))


def client_hello(name):
    ctx = ssl.create_default_context()
    o = ssl.MemoryBIO()
    c = ctx.wrap_bio(ssl.MemoryBIO(), o, server_hostname=name)
    try:
        c.do_handshake()
    except ssl.SSLWantReadError:
        pass
    return o.read()


def fake(answer):
    return lambda name, port, fam, typ: [(fam, typ, 6, "", (a, port)) for a in answer]


def reserve(log, q):
    q.put(proxy.budget(log, proxy.CHUNK))


class T(unittest.TestCase):
    def setUp(self):
        proxy.CAP_ALL, proxy.STALL = 5 << 30, 30

    def test_sni_from_real_hello(self):
        self.assertEqual(proxy.sni(client_hello("chatgpt.com")), "chatgpt.com")
        self.assertIsNone(proxy.sni(b"\x16\x03\x01\x00\x05\x02\x00\x00\x01\x00"))

    def test_refusals(self):
        for name in ["127.0.0.1", "1.1.1.1", "localhost", "", None, "a b.com", "x.com."]:
            self.assertEqual(proxy.checked_address(name, 443, DENY, fake(["8.8.8.8"])), (None, "not a DNS name"), name)

    def test_private_answers(self):
        for a in ["127.0.0.1", "192.168.1.1", "10.0.0.1", "172.16.0.1", "169.254.169.254", "100.64.0.1", "0.0.0.0",
                  "224.0.0.1", "192.0.2.1"]:
            self.assertEqual(proxy.checked_address("rebind.example", 443, DENY, fake([a])), (None, "non-global address"), a)
        self.assertEqual(proxy.checked_address("mixed.example", 443, DENY, fake(["8.8.8.8", "192.168.1.1"])),
                         (None, "non-global address"))
        self.assertEqual(proxy.checked_address("ok.example", 443, DENY, fake(["8.8.8.8"])), ("8.8.8.8", "ok"))

    def test_deny_list(self):
        """MED hairpin: this host's public address and its own subnets are refused; no usable list refuses all"""
        self.assertEqual(proxy.checked_address("home.example", 443, DENY, fake(["81.2.69.7"])), (None, "denied address"))
        self.assertEqual(proxy.checked_address("ok.example", 443, None, fake(["8.8.8.8"])), (None, "no deny list"))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "deny"
            self.assertIsNone(proxy.denied_networks(f))                       # missing
            f.write_text("192.168.1.5/24\n10.0.0.2/8\n")
            self.assertIsNone(proxy.denied_networks(f))                       # no global address in it
            f.write_text("192.168.1.5/24\nnot an address\n")
            self.assertIsNone(proxy.denied_networks(f))                       # unreadable line
            f.write_text("192.168.1.5/24\n8.8.4.4/32\n")
            self.assertEqual(len(proxy.denied_networks(f)), 2)

    def test_budget_under_concurrency(self):
        """HIGH 1: 12 processes reserve at once against a total of 3 chunks: exactly 3 get one; a release frees one"""
        with tempfile.TemporaryDirectory() as d:
            log = str(Path(d) / "net.jsonl")
            proxy.CAP_ALL = 3 * proxy.CHUNK
            ctx = multiprocessing.get_context("fork")
            q = ctx.Queue()
            ps = [ctx.Process(target=reserve, args=(log, q)) for _ in range(12)]
            for p in ps:
                p.start()
            for p in ps:
                p.join(30)
            got = [q.get(timeout=5) for _ in ps]
            self.assertEqual(got.count(True), 3)
            self.assertTrue(proxy.budget(log, -proxy.CHUNK))
            self.assertTrue(proxy.budget(log, proxy.CHUNK))
            self.assertFalse(proxy.budget(log, 1))

    def test_total_cap_stops_the_bytes(self):
        """HIGH 1: a connection that wants more than the total gets no byte past it"""
        with tempfile.TemporaryDirectory() as d:
            log = str(Path(d) / "net.jsonl")
            proxy.CAP_ALL = 2 * proxy.CHUNK
            g, g2 = socket.socketpair()
            s, srv = socket.socketpair()
            up, down, why, unused = proxy.pump(g2.fileno(), g2.fileno(), s, log, b"x" * (3 * proxy.CHUNK), 0, os.getppid())
            self.assertEqual((up, why), (0, "total cap reached"))
            self.assertLessEqual(int(Path(log + ".budget").read_text()), proxy.CAP_ALL)

    def test_server_that_stops_reading(self):
        """HIGH 2: a server that never reads stops the connection after STALL seconds"""
        with tempfile.TemporaryDirectory() as d:
            proxy.CAP_ALL, proxy.STALL = 1 << 40, 1
            g, g2 = socket.socketpair()
            s, srv = socket.socketpair()
            t = time.monotonic()
            with self.assertRaises(TimeoutError):
                proxy.pump(g2.fileno(), g2.fileno(), s, str(Path(d) / "l"), b"x" * (32 << 20), 0, os.getppid())
            self.assertLess(time.monotonic() - t, 10)

    def test_guest_that_stops_reading(self):
        """HIGH 2: a guest that never reads stops the connection after STALL seconds"""
        with tempfile.TemporaryDirectory() as d:
            proxy.CAP_ALL, proxy.STALL = 1 << 40, 1
            g, g2 = socket.socketpair()
            s, srv = socket.socketpair()
            threading.Thread(target=lambda: srv.sendall(b"y" * (64 << 20)), daemon=True).start()
            t = time.monotonic()
            with self.assertRaises(TimeoutError):
                proxy.pump(g2.fileno(), g2.fileno(), s, str(Path(d) / "l"), b"", 0, os.getppid())
            self.assertLess(time.monotonic() - t, 10)

    def test_parent_gone(self):
        with tempfile.TemporaryDirectory() as d:
            g, g2 = socket.socketpair()
            s, srv = socket.socketpair()
            self.assertEqual(proxy.pump(g2.fileno(), g2.fileno(), s, str(Path(d) / "l"), b"", 0, -1)[2], "parent gone")

    def test_whole_connection_and_log(self):
        """main(): the bytes pass unchanged both ways, the log line has name, bytes and outcome"""
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        got = {}

        def serve():
            c, _ = srv.accept()
            got["first"] = c.recv(65536)
            c.sendall(b"pong")
            c.close()
        threading.Thread(target=serve, daemon=True).start()
        hello = client_hello("api.example.org")
        with tempfile.TemporaryDirectory() as d:
            log, deny = Path(d) / "net.jsonl", Path(d) / "deny"
            deny.write_text("81.2.69.7/32\n")
            a, b = socket.socketpair()
            port = srv.getsockname()[1]
            code = (f"import sys,socket;sys.path.insert(0,{str(H)!r});import proxy\n"
                    f"proxy.socket.getaddrinfo=lambda *x,**k:[(2,1,6,'',('8.8.8.8',443))]\n"
                    f"def cc(ad,timeout=None):\n s=socket.socket();s.connect(('127.0.0.1',{port}));return s\n"
                    f"proxy.socket.create_connection=cc\n"
                    f"sys.argv=['p',{str(log)!r},{str(deny)!r}]\nproxy.main()")
            p = subprocess.Popen([sys.executable, "-I", "-c", code], stdin=b.fileno(), stdout=b.fileno(), stderr=b.fileno())
            b.close()
            a.sendall(hello)
            a.settimeout(20)
            back = b""
            while True:
                c = a.recv(4096)
                if not c:
                    break
                back += c
            a.close()
            p.wait(30)
            rec = json.loads(log.read_text())
            left = int(Path(str(log) + ".budget").read_text())
            srv.close()
        self.assertEqual((rec["name"], rec["addr"], rec["up"], rec["down"], rec["outcome"]),
                         ("api.example.org", "8.8.8.8", len(hello), 4, "closed"), rec)
        self.assertEqual(got["first"], hello)
        self.assertEqual(back, b"pong")
        self.assertEqual(left, len(hello) + 4)   # the unused part of the chunk went back

    def test_nothing_to_guest_on_error(self):
        """a refused connection writes nothing back into the guest's stream (stderr included)"""
        with tempfile.TemporaryDirectory() as d:
            a, b = socket.socketpair()
            p = subprocess.Popen([sys.executable, "-I", str(H / "proxy.py"), str(Path(d) / "l"), str(Path(d) / "none")],
                                 stdin=b.fileno(), stdout=b.fileno(), stderr=b.fileno())
            b.close()
            a.sendall(client_hello("x.example")[:5] + b"\x00" * 3)
            a.shutdown(socket.SHUT_WR)
            a.settimeout(30)
            self.assertEqual(a.recv(100), b"")
            p.wait(30)
            self.assertTrue(json.loads((Path(d) / "l").read_text())["outcome"].startswith("error"))

    def test_stop_time_in_boot(self):
        """MED: the run ends by 22:25 today; under 10 minutes left (or past it) is refused by boot.py"""
        src = PATCH_ADDED
        fn = next(n for n in ast.parse(src[src.index("def stop_seconds"):src.index("if FWD:")]).body if isinstance(n, ast.FunctionDef) and n.name == "stop_seconds")
        ns = {}
        exec(compile(ast.Module([fn], []), "boot", "exec"), ns)

        def at(h, m):
            return ns["stop_seconds"](datetime.datetime(2026, 12, 18, h, m))
        self.assertEqual(at(8, 0), 14 * 3600 + 25 * 60)
        self.assertEqual(at(22, 0), 1500)
        self.assertLess(at(22, 20), 600)
        self.assertLess(at(23, 0), 0)
        self.assertIn('assert int(SECONDS) >= 600', src)
        self.assertIn('(["timeout", "-k", "30", SECONDS] if FWD else [])', src)   # the lock wait counts too


if __name__ == "__main__":
    unittest.main()
