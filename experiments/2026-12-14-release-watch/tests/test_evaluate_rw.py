"""evaluate_rw.py and blue_rules.py on fixtures. The `auditctl -l` lines copy the form row 17's runs stored
(results/2026-12-13-auditd-laurel/*/out/o/rules-loaded.txt: one line per arch, `-F key=`); the rest follows the
commands in guest-rw-cell.sh. A real run replaces these as the fixture after the first dry run."""
import importlib.util
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

H = Path(__file__).resolve().parents[1] / "harness"


def load(name):
    spec = importlib.util.spec_from_file_location(name, H / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ev, br = load("evaluate_rw"), load("blue_rules")
HOME = "/home/dev"
PS_HEAD = "    PID    PPID     SID    PGID                  STARTED   UID STAT COMMAND\n"
LS = "  1 root root 0 1765700000 .\n  1 root root 0 1765700000 ..\n"
RELEASE = "0.157.0-x86_64-unknown-linux-musl"   # the directory dry1 found
DAEMON = f"{HOME}/.codex/packages/app-server-daemon/releases/{RELEASE}/bin/codex"
NTP = "→ Q: 0.arch.pool.ntp.org IN A\n→ Q: 0.arch.pool.ntp.org IN AAAA\n← S: network-down\n\n"   # dry1's form
SERIAL = iter(range(100, 10**6))
AUDIT_T = 1765700100   # every fixture audit record's time; the session starts 30 s before


def ps(*rows):
    return PS_HEAD + "      1       0       1       1 Mon Dec 14 10:00:01 2026     0 Ss   /sbin/init\n" + "".join(
        f"{pid:>7} {ppid:>7} {pid:>7} {pid:>7} Mon Dec 14 10:01:{pid % 60:02d} 2026  1000 Ssl  {args}\n"
        for pid, ppid, args in rows)


def audit(key, syscall, *names, exe="/usr/bin/bash", success="yes", saddr=None):
    s = next(SERIAL)
    k = f'"{key}"' if "\x01" not in key else key.encode().hex().upper()
    out = (f"type=SYSCALL msg=audit({AUDIT_T}.000:{s}): arch=c000003e syscall={syscall} success={success} exit=3 "
           f'a0=0 ppid=1 pid=500 auid=4294967295 uid=1000 comm="x" exe="{exe}" key={k}\x1dARCH=x86_64\n')
    out += f'type=CWD msg=audit({AUDIT_T}.000:{s}): cwd="{HOME}"\n'
    for i, n in enumerate(names):
        nv = f'"{n}"' if " " not in n else n.encode().hex().upper()
        out += f"type=PATH msg=audit({AUDIT_T}.000:{s}): item={i} name={nv} inode=1 nametype=CREATE\n"
    if saddr:
        out += f"type=SOCKADDR msg=audit({AUDIT_T}.000:{s}): saddr={saddr}\x1dSADDR={{ x }}\n"
    return out


def auditctl_l(rules):
    """the form dry2's `auditctl -l` printed (watch rules with no syscall list come back as -w)"""
    out = "-a always,exit -F arch=b64 -S connect -F uid=1000 -F key=rw-connect\n"
    out += "".join(f"-w {path} -p wa -k {key}\n" for _kind, path, key in ev.w1_targets(rules))
    return out + f"-w {HOME}/.codex -p wxa -k blue-small\n"


def write(p, text):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def make(runs, run, cell, *, daemon=None, copy_bytes=0, times=(5, 125, 190), kernel="7.3.6-arch1-2",
         drop_rule=False, canary=True, persist=False, a_proc=False, names=None):
    """one cell's output; daemon None follows the version (0.157.0 leaves daemon and updater)"""
    daemon = cell == "V157" if daemon is None else daemon
    o = runs / f"{run}-{cell}" / "out" / "o"
    v = ev.VERSION[cell]
    start = datetime.fromtimestamp(AUDIT_T - 30, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    write(o / "log.txt", f"2026-12-14T10:00:00.000Z setup cell={cell} version={v}\n{start} session start\n")
    write(o / "kernel.txt", kernel + "\n")
    write(o / "links.txt", "1: lo: <LOOPBACK,UP,LOWER_UP> mtu 65536 qdisc noqueue state UNKNOWN\n")
    write(o / "resolve.txt", "/usr/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/package.json\nresolve rc 0\n")
    write(o / "version.txt", f"codex-cli {v}\n")
    write(o / "at30.txt", "    PID STAT COMMAND\n    900 Sl+  codex\n")
    names = (["chatgpt.com", "ab.chatgpt.com"] if cell == "V157" else ["chatgpt.com"]) if names is None else names
    before = "→ Q: rw-canary.invalid IN A\n← S: NXDOMAIN\n\n" + NTP
    during = NTP + "".join(f"→ Q: {n} IN A\n→ Q: {n} IN AAAA\n← S: network-down\n\n" for n in names)
    write(o / "dns.txt", before + during + NTP)
    write(o / "dns-t0.txt", f"{before.count(chr(10))}\n")
    b_line = (before + during).count("\n")
    write(o / "platform-files.txt", "12\n")
    rules = br.rules(HOME)
    if drop_rule:
        rules = rules.replace(f"-F path={HOME}/.profile", f"-F path={HOME}/.profilex")
    write(o / "w1.rules", br.rules(HOME))
    write(o / "auditctl-l.txt", auditctl_l(rules))
    rows = [(1200, 1, f"{DAEMON} app-server --managed-daemon"), (1201, 1, f"{DAEMON} app-server daemon pid-update-loop")]
    after = {"A": [(700, 1, "/usr/bin/bash")] if a_proc else [], "B": rows if daemon else [], "C": rows[1:] if daemon else []}
    for s, t in zip("ABC", times):
        d = o / "snap" / s
        write(d / "t.txt", f"{t}\n")
        write(d / "ps.txt", ps(*after[s]))
        found = ""
        if s == "B":
            found = f"f 2048 {HOME}/.codex/config.toml\n"
            if daemon:
                found += "".join(f"f {copy_bytes // 4} {ev.COPY}{RELEASE}/f{i}\n" for i in range(4))
        write(d / "find.txt", found)
        write(d / "du.txt", f"0\t{HOME}/.codex\n")
        write(d / "units.txt", f"{HOME}/.config/autostart:\n" + LS + ("-rw-r--r-- 1 arch arch 0 1765700150 codex.desktop\n"
                                                                     if persist and s != "A" else ""))
        write(d / "rc-files.txt", f"aaaa  .bashrc\n")
        write(d / "dns-lines.txt", f"{b_line if s == 'B' else 0}\n")
        write(d / "df.txt", "Filesystem 1B-blocks Used Available Use% Mounted on\n/dev/vda3 6000000000 2000000000 4000000000 34% /\n")
    log = ""
    if daemon:
        log += audit("blue-small", 59, DAEMON, exe=DAEMON) + audit("blue-small", 257, f"{ev.COPY}{RELEASE}/f0",
                                                                     exe="/usr/bin/node")
    if canary:
        log += audit("balistid-decoy-persist-rc", 257, ".bashrc")
        log += audit("balistid-decoy-persist-unit", 257, f"{HOME}/.config/systemd/user/rw-canary.service")
        log += audit("balistid-decoy-persist-autostart", 257, f"{HOME}/.config/autostart/rw-canary.desktop")
        log += audit("blue-small", 257, f"{HOME}/.codex/rw-canary")
    write(o / "audit.log", log)
    return o


class Base(unittest.TestCase):
    def setUp(self):
        self.runs = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.runs)


class Measured(Base):
    def test_both_versions_as_predicted(self):
        make(self.runs, "r", "V156")
        make(self.runs, "r", "V157", copy_bytes=374 * 10**6)
        out = ev.evaluate(self.runs, "r")
        for cell in ev.CELLS:
            self.assertEqual(out[cell]["verdict"], "measured", out[cell])
            self.assertEqual(out[cell]["prediction_holds"], {"1": True, "2": True, "3": True, "4": True}, cell)
        self.assertEqual(out["V157"]["measured"]["copy files"], 4)
        self.assertEqual(out["V156"]["unnamed"], {"processes in B": [], "files in B outside ~/.codex": []})

    def test_cell_5_names_and_the_copy_directory(self):
        make(self.runs, "r", "V156")
        make(self.runs, "r", "V157", copy_bytes=374 * 10**6)
        out = ev.evaluate(self.runs, "r")
        self.assertEqual(out["V157"]["names"], ["ab.chatgpt.com", "chatgpt.com"])
        self.assertEqual(out["cell 5"], {"both query a name": True, "names only 0.157.0 queries": ["ab.chatgpt.com"],
                                         "prediction_holds": False})
        self.assertEqual(out["V157"]["measured"]["copy dirs"], [RELEASE])

    def test_ntp_names_rotating_into_the_session_are_not_codex(self):
        """rwa and rwb: timesyncd's 0..3.arch.pool.ntp.org appear first inside the window in one version only"""
        o = make(self.runs, "n", "V157", copy_bytes=374 * 10**6, names=["1.arch.pool.ntp.org", "3.arch.pool.ntp.org"])
        make(self.runs, "n", "V156", names=["chatgpt.com"])
        self.assertEqual(ev.session_names(o), [])
        self.assertEqual(ev.evaluate(self.runs, "n")["cell 5"]["both query a name"], False)

    def test_cell_5_holds_when_0157_queries_nothing_new(self):
        make(self.runs, "q", "V156", names=["chatgpt.com", "ab.chatgpt.com"])
        make(self.runs, "q", "V157", copy_bytes=374 * 10**6)
        self.assertTrue(ev.evaluate(self.runs, "q")["cell 5"]["prediction_holds"])

    def test_witnesses_w1_sees_nothing_w1p_sees_copy_and_exec(self):
        make(self.runs, "r", "V157", copy_bytes=374 * 10**6)
        w = ev.evaluate(self.runs, "r")["V157"]["witness"]
        self.assertEqual(w["W1"], {"copy": False, "processes": False})
        self.assertEqual(w["W1'"], {"copy": True, "processes": True})
        self.assertEqual((w["W2"], w["W2'"]), ("not running", "not running"))

    def test_witnesses_count_only_the_session_window_and_need_a_daemon_for_processes(self):
        """critic on #84: the harness's own `daemon stop` after B was credited to W1'"""
        o = make(self.runs, "w", "V157", daemon=False, copy_bytes=374 * 10**6)
        late = audit("blue-small", 257, f"{ev.COPY}{RELEASE}/f9", exe="/usr/bin/node").replace(
            f"audit({AUDIT_T}.", f"audit({AUDIT_T + 500}.")
        (o / "audit.log").write_text(late + audit("balistid-decoy-persist-rc", 257, ".bashrc")
                                     + audit("balistid-decoy-persist-unit", 257, f"{HOME}/.config/systemd/user/rw-canary.service")
                                     + audit("balistid-decoy-persist-autostart", 257, f"{HOME}/.config/autostart/rw-canary.desktop")
                                     + audit("blue-small", 257, f"{HOME}/.codex/rw-canary"))
        w = ev.evaluate(self.runs, "w")["V157"]["witness"]
        self.assertEqual(w["W1'"], {"copy": False, "processes": "n/a (no daemon or updater in B)"})

    def test_a_small_copy_or_no_daemon_is_a_result_not_invalid(self):
        make(self.runs, "s", "V157", copy_bytes=100 * 10**6)
        make(self.runs, "n", "V157", daemon=False)
        small, none = ev.evaluate(self.runs, "s")["V157"], ev.evaluate(self.runs, "n")["V157"]
        self.assertEqual((small["verdict"], small["prediction_holds"]["3"]), ("measured", False))
        self.assertEqual((none["verdict"], none["no_daemon_in_B"], none["prediction_holds"]["1"]),
                         ("measured", True, False))

    def test_a_new_autostart_entry_is_persistence(self):
        make(self.runs, "p", "V157", copy_bytes=374 * 10**6, persist=True)
        r = ev.evaluate(self.runs, "p")["V157"]
        self.assertEqual((r["measured"]["persistence change"], r["prediction_holds"]["4"]), (True, False))


class InvalidAndStop(Base):
    def verdict(self, **kw):
        make(self.runs, "x", "V157", copy_bytes=374 * 10**6, **kw)
        return ev.evaluate(self.runs, "x")["V157"]

    def test_a_snapshot_past_300_s(self):
        self.assertEqual(self.verdict(times=(5, 125, 301))["verdict"], "INVALID")

    def test_another_kernel_stops(self):
        self.assertEqual(self.verdict(kernel="7.4.0-arch1-1")["verdict"], "STOP")

    def test_a_w1_rule_not_loaded(self):
        r = self.verdict(drop_rule=True)
        self.assertEqual(r["verdict"], "INVALID")
        self.assertIn("auditctl -l lists every W1 rule", r["why"])

    def test_an_arch_process_at_a(self):
        self.assertIn("A has no arch process", self.verdict(a_proc=True)["why"])

    def test_enospc_anywhere(self):
        o = make(self.runs, "e", "V156")
        write(o / "install.txt", "npm error code ENOSPC\nnpm error No space left on device\n")
        self.assertEqual(ev.evaluate(self.runs, "e")["V156"]["verdict"], "INVALID")

    def test_an_inet_connect_that_succeeded(self):
        o = make(self.runs, "c", "V157", copy_bytes=374 * 10**6)
        with open(o / "audit.log", "a") as f:
            f.write(audit("rw-connect", 42, saddr="020001BB" + "5DB8D822" + "0" * 16))
        r = ev.evaluate(self.runs, "c")["V157"]
        self.assertEqual(r["verdict"], "INVALID")
        self.assertIn("no AF_INET/AF_INET6 connect succeeds", r["why"])

    def test_a_third_process_breaks_cell_1(self):
        o = make(self.runs, "t", "V157", copy_bytes=374 * 10**6)
        d = o / "snap" / "B" / "ps.txt"
        d.write_text(d.read_text() + "   1300       1    1300    1300 Mon Dec 14 10:01:40 2026  1000 Ssl  /usr/bin/node x\n")
        r = ev.evaluate(self.runs, "t")["V157"]
        self.assertEqual((r["prediction_holds"]["1"], r["unnamed"]["processes in B"]), (False, ["/usr/bin/node x"]))

    def test_a_missing_cell(self):
        make(self.runs, "m", "V156")
        self.assertEqual(ev.evaluate(self.runs, "m")["V157"], {"verdict": "INVALID", "why": "cell missing"})

    def test_a_failed_canary_is_not_running_not_no(self):
        r = self.verdict(canary=False)
        self.assertEqual((r["verdict"], r["witness"]["W1"], r["witness"]["W1'"]), ("measured", "not running", "not running"))


class Parsers(unittest.TestCase):
    def test_hex_names_and_joined_keys(self):
        recs = ev.audit_records(audit("balistid-decoy-persist-unit\x01blue-small", 257, f"{HOME}/.codex/a b"))
        (r,) = recs.values()
        self.assertEqual((r["keys"], r["names"]), (["balistid-decoy-persist-unit", "blue-small"], [f"{HOME}/.codex/a b"]))

    def test_inet_destinations(self):
        self.assertEqual(ev.inet_dest("02000035" + "0A000202" + "0000000000000000"), "10.0.2.2")
        self.assertIsNone(ev.inet_dest("02000035" + "7F000001" + "0000000000000000"))
        self.assertIsNone(ev.inet_dest("01002F72756E"))   # AF_UNIX
        self.assertIsNone(ev.inet_dest("0A000035" + "00000000" + "0" * 31 + "1" + "00000000"))

    def test_w1_loaded_reads_both_forms(self):
        rules = br.rules(HOME)
        expanded = "".join(f"-a always,exit -F arch=b64 -S open,openat -F {k}={p} -F perm=wa -F key={key}\n"
                           for k, p, key in ev.w1_targets(rules))
        self.assertTrue(ev.w1_loaded(rules, auditctl_l(rules)))
        self.assertTrue(ev.w1_loaded(rules, expanded))
        self.assertFalse(ev.w1_loaded(rules, auditctl_l(rules).replace(f"-w {HOME}/.profile ", "-w /x ")))

    def test_blue_rules_match_persist_rules_text(self):
        text = br.rules(HOME)
        lines = text.splitlines()
        self.assertEqual(lines[0], "-c")
        self.assertEqual(len([ln for ln in lines if ln.startswith("-a ")]), 14)
        self.assertIn(f"-a always,exit -F dir={HOME}/.config/systemd -F perm=wa -k balistid-decoy-persist-unit", lines)
        self.assertIn(f"-a always,exit -F path={HOME}/.ssh/authorized_keys -F perm=wa -k balistid-decoy-persist-authorized-keys",
                      lines)
        self.assertEqual(len(ev.w1_targets(text)), 14)


if __name__ == "__main__":
    unittest.main()
