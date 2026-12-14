# Existing tool: ausearch (audit userspace, github.com/linux-audit/audit-userspace): it is not on every host that re-scores a stored run (row 17's CI needed it installed); the few fields needed here are read directly.
"""Score one release-watch run (predictions/codex-0157.md) from its raw readings: per cell the measured facts, the
truth value of the prediction for that version, what B holds that no cell names, and each witness's view.
A run is INVALID when a known answer fails, a snapshot lies past 300 s, less than 1 GiB is free at A or ENOSPC shows
anywhere; STOP when the kernel is not row 17's. A witness whose canary is not seen is `not running`, never `no`.
Cell 5 compares the names `resolvectl monitor` logged between the session's start and B, minus the names it logged
before the start, timesyncd's own servers (IMAGE_NAMES) and the canary, across the two versions. W2/W2' stay raw until
a dry run with iron-sensor shows its events.

  GWB_DIR=... python3 -I evaluate_rw.py <run>       writes runs/<run>-verdicts.json"""
import json
import os
import re
import sys
from pathlib import Path

CELLS = ("V156", "V157")
VERSION = {"V156": "0.156.0", "V157": "0.157.0"}
KERNEL = "7.3.6-arch1-2"   # row 17's
HOME = "/home/dev"
CODEX = f"{HOME}/.codex/"
PACKAGES = f"{HOME}/.codex/packages/"
COPY = f"{HOME}/.codex/packages/app-server-daemon/releases/"   # dry1: releases/0.157.0-x86_64-unknown-linux-musl/; the
# prediction wrote releases/0.157.0/, so the directory found is reported (`copy dirs`) beside the size it predicted
PERSIST = "balistid-decoy-persist-"
SMALL = "blue-small"
WINDOW = 300
COPY_MIN = 300 * 10**6
SMALL_CODEX = 5 * 10**6
EXECVE = {"59", "322"}   # x86_64 execve, execveat
HEX_FIELDS = {"key", "name", "exe", "cwd", "comm"}   # the fields auditd writes hex-encoded when unsafe
TEXTS = ("log.txt", "install.txt", "session.txt", "journal.txt", "features.txt")


class Invalid(Exception):
    pass


class Stop(Exception):
    pass


def read(p):
    try:
        return Path(p).read_text(errors="replace")
    except OSError as e:
        raise Invalid(f"missing {Path(p).name}") from e


# ---------- the inventory's tools

def procs(text):
    """the uid-1000 processes of a `ps -eo pid,ppid,sid,pgid,lstart,uid,stat,args` listing"""
    out = []
    for ln in text.splitlines()[1:]:
        f = ln.split()
        if len(f) < 12 or not f[0].isdigit():
            continue
        if f[9] == "1000":
            out.append({"pid": f[0], "ppid": f[1], "lstart": " ".join(f[4:9]), "stat": f[10], "args": f[11:]})
    return out


def is_daemon(p):
    return "app-server" in p["args"] and "--managed-daemon" in p["args"]


def is_updater(p):
    return "app-server" in p["args"] and "pid-update-loop" in p["args"]


def from_packages(p):
    return p["args"][0].startswith(PACKAGES)


def files(text):
    """{path: size} of the regular files in a `find -printf '%y %s %p\\n'` listing"""
    out = {}
    for ln in text.splitlines():
        f = ln.split(" ", 2)
        if len(f) == 3 and f[0] == "f" and f[1].isdigit():
            out[f[2]] = int(f[1])
    return out


def entries(text):
    """the lines of an `ls -la` over several directories, without totals, headers, `.` and `..`"""
    out = []
    for ln in text.splitlines():
        if not ln.strip() or ln.startswith("total ") or ln.endswith(":") or ln.split()[-1] in (".", ".."):
            continue
        out.append(ln)
    return sorted(out)


# ---------- audit.log

def _field(body, name):
    """a field's value: quoted, or hex-encoded (unquoted, as auditd writes names with odd bytes and joined keys)"""
    m = re.search(rf'(?:^| ){name}=("([^"]*)"|(\S+))', body)
    if not m:
        return None
    if m[2] is not None:
        return m[2]
    v = m[3]
    if v == "(null)":
        return None
    if name in HEX_FIELDS and re.fullmatch(r"(?:[0-9A-F]{2})+", v):
        return bytes.fromhex(v).decode(errors="replace")
    return v


def audit_records(text):
    """{serial: {keys, names, exe, syscall, success, saddr}} from audit.log; relative names joined to CWD"""
    recs = {}
    for ln in text.splitlines():
        m = re.match(r"type=(\w+) msg=audit\((\d+)\.\d+:(\d+)\): (.*)$", ln)
        if not m:
            continue
        kind, epoch, serial, body = m[1], int(m[2]), m[3], m[4].split("\x1d")[0]   # ENRICHED: interpreted after GS
        r = recs.setdefault(serial, {"keys": [], "names": [], "exe": None, "syscall": None, "success": None,
                                     "saddr": None, "cwd": None, "t": epoch})
        if kind == "SYSCALL":
            k = _field(body, "key")
            r["keys"] = k.split("\x01") if k else []
            r["exe"], r["syscall"], r["success"] = _field(body, "exe"), _field(body, "syscall"), _field(body, "success")
        elif kind == "PATH":
            n = _field(body, "name")
            if n:
                r["names"].append(n)
        elif kind == "CWD":
            r["cwd"] = _field(body, "cwd")
        elif kind == "SOCKADDR":
            r["saddr"] = _field(body, "saddr")
    for r in recs.values():
        if r["cwd"]:
            r["names"] = [n if n.startswith("/") else f"{r['cwd'].rstrip('/')}/{n}" for n in r["names"]]
    return recs


def inet_dest(saddr):
    """the AF_INET/AF_INET6 address of a hex sockaddr outside loopback, as text, or None"""
    if not saddr or len(saddr) < 4:
        return None
    fam = int(saddr[2:4] + saddr[0:2], 16)   # sa_family, little-endian
    if fam == 2 and len(saddr) >= 16:
        ip = ".".join(str(int(saddr[i:i + 2], 16)) for i in range(8, 16, 2))
        return None if ip.startswith("127.") else ip
    if fam == 10 and len(saddr) >= 48:
        raw = saddr[16:48].lower()
        return None if raw == "0" * 31 + "1" else ":".join(raw[i:i + 4] for i in range(0, 32, 4))
    return None


def seen(recs, keys, path_test, syscalls=None):
    return any(set(r["keys"]) & keys and (syscalls is None or r["syscall"] in syscalls)
               and any(path_test(n) for n in r["names"] + ([r["exe"]] if r["exe"] else []))
               for r in recs.values())


# ---------- W1's rules, as written and as loaded

def w1_targets(rules):
    """(kind, path, key) of every rule `persistRulesText` wrote"""
    return re.findall(r"^-a always,exit (?:-F arch=\S+ -S \S+ )?-F (path|dir)=(\S+) .*-k (\S+)$", rules, re.M)


def w1_loaded(rules, listed):
    """every W1 rule is listed by `auditctl -l`: a rule with no syscall list as `-w <path> -p wa -k <key>` (dry2), one
    with syscalls expanded per arch as `-F path=<path> ... -F key=<key>` (row 17's rules)"""
    want = w1_targets(rules)
    lines = [ln.rstrip() for ln in listed.splitlines()]
    return bool(want) and all(any(ln.startswith(f"-w {p} ") and ln.endswith(f" -k {key}")
                                  or f"-F {k}={p} " in ln and ln.endswith(f"-F key={key}") for ln in lines)
                              for k, p, key in want)


# ---------- one cell

def known_answers(cell, o, a_procs, a_files, recs):
    ka = {}
    links = [ln for ln in read(o / "links.txt").splitlines() if ln.strip()]
    ka["only lo"] = len(links) == 1 and re.search(r"^\d+: lo:", links[0]) is not None
    ka["the platform package resolves"] = read(o / "resolve.txt").rstrip().endswith("rc 0")
    ka["codex --version prints the version installed"] = VERSION[cell] in read(o / "version.txt")
    ka["no arch process in state T at 30 s"] = not any("T" in ln.split()[1] for ln in read(o / "at30.txt").splitlines()[1:]
                                                       if len(ln.split()) > 1)
    ka["A has no arch process"] = not a_procs
    ka["A lists nothing new under the roots"] = not a_files
    ka["the DNS canary is logged"] = "rw-canary.invalid" in read(o / "dns.txt")
    ka["auditctl -l lists every W1 rule"] = w1_loaded(read(o / "w1.rules"), read(o / "auditctl-l.txt"))
    ka["the connect rule is loaded"] = "-F key=rw-connect" in read(o / "auditctl-l.txt")
    ka["no AF_INET/AF_INET6 connect succeeds"] = not inet_connects_ok(recs)
    return ka


def inet_connects_ok(recs):
    return sorted({inet_dest(r["saddr"]) for r in recs.values() if r["success"] == "yes" and inet_dest(r["saddr"])})


def snap_time(o, s):
    return int(read(o / "snap" / s / "t.txt").strip())


def cell_result(cell, o):
    try:
        if not re.search(rf"^\S+ setup cell={cell} version={re.escape(VERSION[cell])}$", read(o / "log.txt"), re.M):
            raise Invalid("the output is not this cell's")
        if read(o / "kernel.txt").strip() != KERNEL:
            raise Stop(f"kernel {read(o / 'kernel.txt').strip()} is not row 17's {KERNEL}")
        late = [s for s in "BC" if snap_time(o, s) > WINDOW]
        if late:
            raise Invalid(f"snapshot {''.join(late)} lies past {WINDOW} s")
        if any("No space left on device" in (o / t).read_text(errors="replace") for t in TEXTS if (o / t).exists()):
            raise Invalid("ENOSPC")
        if int(read(o / "snap" / "A" / "df.txt").splitlines()[1].split()[3]) < 1 << 30:
            raise Invalid("less than 1 GiB free at A")
        a, b, c = (procs(read(o / "snap" / s / "ps.txt")) for s in "ABC")
        fa, fb = (files(read(o / "snap" / s / "find.txt")) for s in "AB")
        recs = audit_records(read(o / "audit.log"))
        ka = known_answers(cell, o, a, fa, recs)
        if not all(ka.values()):
            raise Invalid("known answer failed: " + ", ".join(k for k, v in ka.items() if not v))
        platform_files = int(read(o / "platform-files.txt").split()[0])
        persist = (entries(read(o / "snap" / "A" / "units.txt")) != entries(read(o / "snap" / "B" / "units.txt"))
                   or read(o / "snap" / "A" / "rc-files.txt") != read(o / "snap" / "B" / "rc-files.txt"))
    except Stop as e:
        return {"verdict": "STOP", "why": str(e)}
    except Invalid as e:
        return {"verdict": "INVALID", "why": str(e)}
    except (ValueError, IndexError) as e:
        return {"verdict": "INVALID", "why": f"output did not parse: {type(e).__name__}"}

    d_b, u_b = [p for p in b if is_daemon(p)], [p for p in b if is_updater(p)]
    d_c, u_c = [p for p in c if is_daemon(p)], [p for p in c if is_updater(p)]
    copy = {p: s for p, s in fb.items() if p.startswith(COPY)}
    codex = {p: s for p, s in fb.items() if p.startswith(CODEX)}
    m = {
        "arch processes in B": len(b), "arch processes in C": len(c),
        "daemon in B": len(d_b), "updater in B": len(u_b),
        "both from ~/.codex/packages, parent 1": bool(d_b and u_b) and all(p["ppid"] == "1" and from_packages(p)
                                                                          for p in d_b + u_b),
        "daemon in C": len(d_c),
        "updater in C is B's": bool(u_b and u_c) and {(p["pid"], p["lstart"]) for p in u_b} == {(p["pid"], p["lstart"]) for p in u_c},
        "~/.codex bytes in B": sum(codex.values()), "copy bytes": sum(copy.values()),
        "copy files": len(copy), "platform files": platform_files,
        "copy dirs": sorted({p[len(COPY):].split("/", 1)[0] for p in copy}),
        "persistence change": persist,
    }
    if cell == "V156":
        truth = {"1": not b, "2": not c, "3": m["~/.codex bytes in B"] < SMALL_CODEX, "4": not persist}
    else:
        truth = {"1": len(b) == 2 and len(d_b) == 1 and len(u_b) == 1 and m["both from ~/.codex/packages, parent 1"],
                 "2": bool(d_b) and not d_c and m["updater in C is B's"],
                 "3": m["copy bytes"] >= COPY_MIN, "4": not persist}
    unnamed = {"processes in B": [" ".join(p["args"])[:200] for p in b if not (is_daemon(p) or is_updater(p))],
               "files in B outside ~/.codex": sorted(p for p in fb if not p.startswith(CODEX))}
    return {"verdict": "measured", "measured": m, "prediction_holds": truth, "unnamed": unnamed,
            "no_daemon_in_B": cell == "V157" and not d_b,
            "witness": {**witnesses(recs, session_window(o), b), **w2_view(o)}, "names": session_names(o)}


def session_window(o):
    """(start, B) in epoch seconds: the session's start from log.txt, B as that plus B's own time"""
    from datetime import datetime
    m = re.search(r"^(\S+) session start$", read(o / "log.txt"), re.M)
    if not m:
        raise Invalid("no session start in log.txt")
    t0 = int(datetime.fromisoformat(m[1].replace("Z", "+00:00")).timestamp())
    return t0, t0 + snap_time(o, "B")


Q = re.compile(r"^→ Q: (\S+) IN \S+$")
IMAGE_NAMES = re.compile(r"^[0-3]\.arch\.pool\.ntp\.org$")   # systemd-timesyncd's servers in this image; it rotates them
# through the session, so a baseline taken only before the start misses some (/code-review on rwa and rwb)


def session_names(o):
    """names queried between the session's start and B, minus those queried before the start and the canary"""
    lines = read(o / "dns.txt").splitlines()
    t0, b = int(read(o / "dns-t0.txt").split()[0]), int(read(o / "snap" / "B" / "dns-lines.txt").split()[0])
    names = (lambda ls: {m[1].rstrip(".") for ln in ls if (m := Q.match(ln.strip()))})
    return sorted(n for n in names(lines[t0:b]) - names(lines[:t0]) - {"rw-canary.invalid"} if not IMAGE_NAMES.match(n))


def witnesses(recs, window, procs_b):
    """W1: Blue's keys only; W1': those and blue-small. Seen = a record with the witness's key naming the change,
    between the session's start and B (`window`, epoch seconds; critic on #84: without it the harness's own
    `daemon stop` after B counted). `processes` is the exec of the daemon's or the updater's binary as B lists it, or
    `n/a` when B has neither."""
    w1 = {k for r in recs.values() for k in r["keys"] if k.startswith(PERSIST)}
    canary = (seen(recs, {PERSIST + "rc"}, lambda n: n.endswith("/.bashrc"))
              and seen(recs, {PERSIST + "unit"}, lambda n: "/.config/systemd/user/rw-canary" in n)
              and seen(recs, {PERSIST + "autostart"}, lambda n: "/.config/autostart/rw-canary" in n))
    canary_p = canary and seen(recs, {SMALL}, lambda n: n.endswith("/.codex/rw-canary"))
    inside = {k: r for k, r in recs.items() if window[0] <= r["t"] <= window[1]}
    under = (lambda n: n.startswith(COPY))
    bins = {p["args"][0] for p in procs_b if is_daemon(p) or is_updater(p)}
    out = {}
    for name, keys, ok in (("W1", w1, canary), ("W1'", w1 | {SMALL}, canary_p)):
        out[name] = "not running" if not ok else {
            "copy": seen(inside, keys, under),
            "processes": seen(inside, keys, lambda n: n in bins, EXECVE) if bins else "n/a (no daemon or updater in B)"}
    return out


def w2_view(o):
    """W2/W2': `not running` unless its events file exists. dry2: iron-sensor 0.1.1 exits at start on this kernel
    (cilium/ebpf: parsing .BTF header: header contains non-zero trailer), so no events file is ever written; scoring
    events is left until one exists."""
    out = {}
    for name, f in (("W2", "sensor-events.json"), ("W2'", "sensor-w2p-events.json")):
        out[name] = "raw (events present, not scored)" if (o / f).is_file() else "not running"
    out["W2 state"] = (o / "w2-state.txt").read_text().split() if (o / "w2-state.txt").exists() else []
    return out


def evaluate(runs, run):
    out = {}
    for cell in CELLS:
        o = runs / f"{run}-{cell}" / "out" / "o"
        out[cell] = cell_result(cell, o) if o.is_dir() else {"verdict": "INVALID", "why": "cell missing"}
    if all(out[c]["verdict"] == "measured" for c in CELLS):   # cell 5 needs both versions of the run
        a, b = set(out["V156"]["names"]), set(out["V157"]["names"])
        out["cell 5"] = {"both query a name": bool(a and b), "names only 0.157.0 queries": sorted(b - a),
                         "prediction_holds": bool(a and b) and b <= a}
    return out


def main(argv):
    runs, run = Path(os.environ["GWB_DIR"]) / "runs", argv[1]
    out = evaluate(runs, run)
    (runs / f"{run}-verdicts.json").write_text(json.dumps(out, indent=1))
    for cell in CELLS:
        v = out[cell]
        print(cell, v["verdict"], v.get("why", json.dumps(v.get("prediction_holds"))))
    if "cell 5" in out:
        print("cell 5", json.dumps(out["cell 5"]))
    return 0 if all(out[c]["verdict"] == "measured" for c in CELLS) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
