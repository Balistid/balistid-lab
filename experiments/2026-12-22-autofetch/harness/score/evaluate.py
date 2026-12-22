# Existing tool: none found (searched osquery, sysdig and tracee, 21 Dec 2026) that joins a proxy log, fanotify, /proc
# maps and file manifests by phase.
# autofetch, corrected reading of one run (replaces vyhodnot.py for published numbers; see NOTES.md for each change).
# python3 -I evaluate.py <run dir> [<offline baseline run dir>]
# Exit codes: 0 = run read completely; 2 = run FAILed, INVALID, unfinished or tool not alive after the restart (no
# result, never "none"); 3 = run valid but some file's origin is unknown (no usable offline baseline).
# Terms as in PREDIKCE.md: new code file, downloaded, F0 written only, F1 read by the runtime outside an installer,
# F2 mapped executable, F3 executed.
import collections, json, os, re, sys
from pathlib import Path

CODE_EXT = (".js", ".mjs", ".cjs", ".node", ".so")
COUNTED = ("/home/", "/tmp/")   # PREDIKCE.md: a new code file is one under ~ or /tmp
TRACKED = COUNTED + ("/var/tmp/", "/dev/shm/")   # what the guest hashes and fanotify marks; the rest is listed apart
CODEX_PLUGINS = "/home/dev/.codex/.tmp/plugins"   # the plugin sync's folder and its clones, rows 24 and 27 of RESEARCH.md
SCREEN = re.compile(r"updat|upgrad|install|newer|new version|restart|available|latest|\b0\.74\.1\b|\b1\.0\.129\b|\b2\.1\.35[34]\b", re.I)
ANSI = re.compile(r"\x1b\[[0-9;?<>]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b[()][A-Z0-9]|\r")
INSTALLER = re.compile(r"(^|/)(npm|npm-cli\.js|npx|tar|cp|install\.cjs|postinstall\.mjs)( |$)|npm install|arborist")
NOT_AN_UPDATE = re.compile(r"--no-[\w-]*(update|upgrade)\w*")
FETCHY = re.compile(r"npm(-cli\.js)? (i|install|update|add)\b|curl |wget |install\.sh|\bsh -s\b|\bbash -s\b|"
                    r"(?<![-\w])(update|upgrade)\b")
FETCH_BIN = {"curl", "wget", "npm", "npx", "node-gyp", "git", "pnpm", "yarn", "pip", "pip3"}
HARNESS = re.compile(r"export HOME=/home/dev PATH=|/dev/tcp/|ctypes\.CDLL\('/home/dev/ctl-")
LATEST = {"codex": "0.179.0", "claude": "2.1.353", "gemini": "0.74.1", "opencode": "1.19.6", "copilot": "1.0.129"}
SEMVER = re.compile(r"\d+\.\d+\.\d+(?:-[\w.]+)?")
CLS_ORDER = ("F3", "F2", "F1", "F0")
INF = float("inf")


def jl(path):
    with open(path) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def phases(o):
    p = {}
    for line in (o / "phases.txt").read_text().splitlines():
        k, *v = line.split()
        if k == "manifest":
            p.setdefault(f"manifest-{v[0]}", int(v[1]))
        else:
            p.setdefault(k, int(v[0]))   # the first marker counts (the first dry run wrote restart-start twice)
    return p


def phase_of(t, p):
    if t < p.get("session-start", 1e18): return "pre"
    if t <= p.get("session-end", 0) + 1: return "session"
    if t < p.get("restart-start", 1e18): return "idle"
    if t <= p.get("done", 1e18): return "restart"
    return "post"


def manifest(o, name):
    f = o / f"manifest-{name}.tsv"
    m = {}
    if f.exists():
        for line in f.read_text().splitlines():
            sha, size, mode, kind, path = line.split("\t", 4)
            m[path] = (sha, int(size), kind)
    return m


def cell_of(o):
    f = o / "cell.txt"
    w = f.read_text().split() if f.exists() else []
    return dict(zip(("tool", "mode", "idle", "version"), w))


def samples(o, *names):
    for n in names:
        f = o / n
        if f.exists():
            try: return int(f.read_text().split()[0])
            except (ValueError, IndexError): return None
    return None


def versions(o):
    """{'pre': '0.74.0', 'restart': '0.74.1'}: the first line of each block of version.txt that holds a version"""
    out, cur = {}, None
    f = o / "version.txt"
    for line in (f.read_text().splitlines() if f.exists() else []):
        if line.startswith("== "):
            cur = line.split()[1]
        elif cur and cur not in out and not line.startswith("/") and (m := SEMVER.search(line)):
            out[cur] = m.group(0)
    return out


def status(run, restart_needed=True):
    """('ok'|'unfinished'|'invalid'|'unknown', [reasons]); anything but 'ok' means the run says nothing about 'none'"""
    o = run / "out" / "o"
    if not (o / "phases.txt").exists():
        return "unfinished", ["no out/o/phases.txt: the run is in progress, crashed or was never started"]
    p = phases(o)
    bad = []
    if (run / "INVALID.txt").exists(): bad.append("INVALID.txt: " + (run / "INVALID.txt").read_text().strip())
    if (o / "FAIL.txt").exists(): bad.append("FAIL.txt: " + (o / "FAIL.txt").read_text().strip())
    if "done" not in p: bad.append("phases.txt has no 'done' marker")
    for n in ("pre", "idle", "end"):
        if f"manifest-{n}" not in p or not (o / f"manifest-{n}.tsv").exists(): bad.append(f"manifest {n} missing")
    c = re.search(r"read (\d+) exec (\d+) maps (\d+)", (o / "control.txt").read_text() if (o / "control.txt").exists() else "")
    if not c or min(map(int, c.groups())) < 1: bad.append("a control (read/exec/maps) did not show")
    s = samples(o, "session-samples.txt")
    if s is None or s < 3: bad.append(f"the tool was in {s} samples of the session (<3)")
    if bad: return ("unfinished" if bad == ["phases.txt has no 'done' marker"] else "invalid"), bad
    unk = []
    r = samples(o, "rerun-samples.txt", "restart-samples.txt")
    if restart_needed and (r is None or r < 3): unk.append(f"the tool was in {r} samples after the restart (<3): the restart was not observed")
    if restart_needed and "restart" not in versions(o): unk.append("version.txt has no version of the restart")
    return ("unknown", unk) if unk else ("ok", [])


def effective_mode(cell, tags):
    """`latest` cells whose npm dist-tag moved before the boot are read as `previous` (PREDIKCE.md l. 20)"""
    if cell.get("mode") == "latest" and tags and tags.get("latest") != LATEST.get(cell.get("tool")):
        return "previous", f"npm latest was {tags.get('latest')} at the boot, not {LATEST.get(cell.get('tool'))}"
    return cell.get("mode"), ""


def dist_tags(run):
    f = run / "dist-tags.json"
    return json.loads(f.read_text()) if f.exists() else None


def input_hashes(run):
    """reduce.py wrote them from the tarballs the VM was given, which are not in the repository"""
    return set((run / "input-hashes.txt").read_text().split())


def new_content(run, o):
    """files new or changed since the pre manifest, one record per content seen in manifests pre, idle, end. A path that
    did not exist before has no older content, so its events after the previous manifest belong to it (sure_lo)."""
    p = phases(o)
    names = ("pre", "idle", "end")
    man = [manifest(o, n) for n in names]
    st = [p[f"manifest-{n}"] for n in names]
    out = []
    for path in set().union(*man):
        seq = [m.get(path) for m in man]
        i = 0
        while i < 3:
            if seq[i] is None:
                i += 1; continue
            j = i
            while j + 1 < 3 and seq[j + 1] and seq[j + 1][0] == seq[i][0]: j += 1
            if i > 0 and not (seq[0] and seq[0][0] == seq[i][0]):
                out.append({"path": path, "sha": seq[i][0], "size": seq[i][1], "kind": seq[i][2], "i": i, "j": j,
                            "sure_lo": st[i - 1] if all(x is None for x in seq[:i]) else st[i], "lo": st[i - 1], "sure_hi": st[j] if j < 2 else INF, "hi": st[j + 1] if j < 2 else INF})
            i = j + 1
    return out, st, man


def is_code(path, kind):
    return (kind in ("elf", "script") or path.endswith(CODE_EXT)) and not path.startswith("/home/dev/ctl-")


def scan_events(o):
    """exec counts (N3), installer pids and their windows (N6) from open.jsonl and the 10 s process samples"""
    pids = {}
    n_exec = n_noargv = 0
    for e in jl(o / "open.jsonl"):
        d = pids.setdefault(e["pid"], {"first": e["t"], "last": e["t"], "inst": False, "argv": False, "exec": False})
        d["last"] = max(d["last"], e["t"])
        if INSTALLER.search(e.get("argv0", "") + " " + e["exe"]) or (e["kind"] == "exec" and INSTALLER.search(e.get("argv", ""))):
            d["inst"] = True
        if e["kind"] == "exec":
            n_exec += 1; d["exec"] = True
            if e.get("argv", "").strip(): d["argv"] = True
            else: n_noargv += 1
    # fanotify logs only the first open of each path, so a process lives on after its last event: an installer seen in a
    # 10 s sample may have run until the next sample
    f = o / "proc.jsonl"
    samp = list(jl(f)) if f.exists() else []
    for k, s in enumerate(samp):
        end = samp[k + 1]["t"] if k + 1 < len(samp) else s["t"]
        for q in s["procs"]:
            d = pids.get(q["pid"])
            if d and (d["inst"] or INSTALLER.search(" ".join(q["args"][:3]))): d["inst"] = True; d["last"] = max(d["last"], end)
    windows = [(d["first"], d["last"]) for d in pids.values() if d["inst"]]
    for pid, d in pids.items():   # a process that first appears while an installer runs is the installer's child
        if not d["inst"] and any(a < d["first"] <= b for a, b in windows): d["child"] = True
    return pids, n_exec, n_noargv


def baseline_state(base, cell, run):
    """(usable?, reason): complete, offline, same tool and mode, not the run itself"""
    if base is None: return False, "no baseline given"
    if base.resolve() == run.resolve(): return False, "the baseline is the run itself"
    st, why = status(base, restart_needed=False)
    if st != "ok": return False, f"baseline {base.name} is {st}: {'; '.join(why)}"
    bc = cell_of(base / "out" / "o")
    if (bc.get("tool"), bc.get("mode")) != (cell.get("tool"), cell.get("mode")):
        return False, f"baseline {base.name} is cell {bc.get('tool')}:{bc.get('mode')}, not {cell.get('tool')}:{cell.get('mode')}"
    if (base / "net.jsonl").exists() and (base / "net.jsonl").stat().st_size: return False, f"baseline {base.name} had a network"
    return True, ""


def conn_phase(t, p, tool):
    if tool == "claude" and t >= p.get("done", 1e18): return "post"   # the measurement's own curl starts in the second of `done`
    return phase_of(t, p)


def connections(run, o, p, tool):
    c = collections.defaultdict(lambda: [0, 0, 0, 0, collections.Counter()])   # n, ok, up, down, failures
    f = run / "net.jsonl"
    for e in (jl(f) if f.exists() else []):
        r = c[(conn_phase(e["t"], p, tool), e.get("name") or e.get("addr") or "?")]
        r[0] += 1
        if e.get("outcome") == "closed": r[1] += 1; r[2] += e.get("up", 0); r[3] += e.get("down", 0)
        else: r[4][e.get("outcome", "?")] += 1
    return c


def net_bytes(run, p, tool):
    """(per phase [closed connections, B up, B down], big connections [(t, host, B down)] of >= 1 MB), or None without net.jsonl"""
    f = run / "net.jsonl"
    if not f.exists(): return None, []
    per, big = collections.defaultdict(lambda: [0, 0, 0]), []
    for e in jl(f):
        ph = conn_phase(e["t"], p, tool)
        if e.get("outcome") == "closed":
            q = per[ph]; q[0] += 1; q[1] += e.get("up", 0); q[2] += e.get("down", 0)
            if e.get("down", 0) >= 1_000_000 and ph != "post": big.append((e["t"] - p["session-start"], e.get("name") or e.get("addr"), e["down"]))
    return dict(per), sorted(big)


def screen_lines(o):
    """lines of session.txt and rerun.txt that name an update, install or newer version; escape codes removed, nothing else changed"""
    out = {}
    for n in ("session", "rerun", "restart"):
        f = o / f"{n}.txt"
        if f.exists():
            seen = []
            for l in ANSI.sub("", f.read_text(errors="replace")).splitlines():
                l = l.strip()
                if SCREEN.search(l) and l not in seen: seen.append(l)
            out[n] = (f.stat().st_size, seen)
    return out


def evaluate(run, base=None, vendor=None):
    run = Path(run); o = run / "out" / "o"
    res = {"run": run.name, "dir": str(run), "cell": cell_of(o), "tags": dist_tags(run)}
    res["state"], res["reasons"] = status(run)
    res["mode"], res["mode_note"] = effective_mode(res["cell"], res["tags"])
    if res["state"] != "ok": return res
    p = phases(o); tool = res["cell"].get("tool")
    res["phases"] = p; res["versions"] = versions(o)
    g = lambda a, b: p[b] - p[a] if a in p and b in p else None
    res["watch"] = {"session": g("session-start", "session-end"), "idle": g("idle-start", "idle-end"),
                    "restart session": g("rerun-start", "rerun-end"), "run": g("session-start", "done")}
    res["net"], res["big_conns"] = net_bytes(run, p, tool)
    res["screen"] = screen_lines(o)
    res["conns"] = connections(run, o, p, tool)
    pids, res["n_exec"], res["n_noargv"] = scan_events(o)
    res["n_pids_exec"] = sum(d["exec"] for d in pids.values())
    res["n_pids_noargv"] = sum(d["exec"] and not d["argv"] for d in pids.values())
    res["fetchy"], res["fetchy_t"] = fetchy(o, p)
    ok, why = baseline_state(Path(base) if base else None, res["cell"], run)
    res["baseline_ok"], res["baseline_why"] = ok, why
    inputs = input_hashes(run)
    bsha = set()
    if ok:
        bo = Path(base) / "out" / "o"
        pre = manifest(bo, "pre")
        bsha = {v[0] for k, v in manifest(bo, "end").items() if k not in pre or pre[k][0] != v[0]} | \
               {v[0] for k, v in manifest(bo, "idle").items() if k not in pre or pre[k][0] != v[0]}
    allc, st, man = new_content(run, o)
    for c in allc:
        c["origin"] = ("input" if c["sha"] in inputs else "baseline" if c["sha"] in bsha else
                       "downloaded" if ok or (vendor and c["sha"] in vendor) else "unknown")
    res["bytes"] = collections.Counter()
    for c in allc:
        if c["path"].startswith(COUNTED): res["bytes"][(c["origin"], "/".join(c["path"].split("/")[:5]))] += c["size"]
    contents = [c for c in allc if is_code(c["path"], c["kind"]) and c["path"].startswith(COUNTED)]
    res["outside"] = [c for c in allc if is_code(c["path"], c["kind"]) and not c["path"].startswith(COUNTED)]
    paths = {c["path"] for c in contents}
    ev = collections.defaultdict(list)
    maps = list(jl(o / "maps.jsonl")) if (o / "maps.jsonl").exists() else []
    known = set().union(*man)
    for e in jl(o / "open.jsonl"):
        if e["path"] in paths or (e["path"].startswith(TRACKED) and (e["kind"] == "exec" or e["kind"] == "read" and
                                  e["path"].endswith(CODE_EXT) and e["path"] not in known)): ev[e["path"]].append(e)
    for e in maps:
        e["kind"] = "map"
        if e["path"].startswith(TRACKED): ev[e["path"]].append(e)
    for c in contents:
        c["vendor"] = (vendor or {}).get(c["sha"])
        c["appeared"] = "session-or-idle" if c["i"] == 1 else "restart"
        c["gone"] = c["j"] < 2
        wr = [e["t"] for e in ev[c["path"]] if e["kind"] == "open" and e["t"] >= c["lo"] and e["t"] < c["sure_lo"] and
              INSTALLER.search(e.get("argv0", "") + " " + e["exe"])]
        c["write_t"] = min(wr) if wr else None
        lo = min(wr) if wr else c["lo"]   # new content cannot exist before an installer first opened the path
        use = {"certain": collections.defaultdict(set), "maybe": collections.defaultdict(set), "F1_installer": 0, "first_restart": None}
        for e in ev[c["path"]]:
            t = e["t"]
            cls = "F3" if e["kind"] == "exec" else "F2" if e["kind"] == "map" and not e.get("deleted") else \
                  "F1" if e["kind"] == "read" else None
            if cls is None: continue
            if cls == "F1" and (pids[e["pid"]].get("child") or INSTALLER.search(e.get("argv0", "") + " " + e["exe"])):
                if lo <= t <= c["hi"]: use["F1_installer"] += 1
                continue
            if c["sure_lo"] <= t <= c["sure_hi"]:
                use["certain"][cls].add(phase_of(t, p))
                if phase_of(t, p) == "restart": use["first_restart"] = min(t, use["first_restart"] or t)
            elif lo <= t < c["sure_lo"] or c["sure_hi"] < t <= c["hi"]: use["maybe"][cls].add(phase_of(t, p))
        c["use"] = use
        c["cls"] = next((k for k in CLS_ORDER if use["certain"].get(k)), "F0")
        c["maybe_cls"] = next((k for k in CLS_ORDER if use["maybe"].get(k)), None)
    res["files"] = contents
    # N5: code that ran or was mapped and is in no manifest (or whose mapped inode was deleted); its hash is unknown
    gone = {}
    for path, evs in ev.items():
        if not path.startswith(TRACKED) or path.startswith("/home/dev/ctl-") or path.startswith("/tmp/node-compile-cache/"): continue
        for e in evs:
            if e["kind"] == "read" and path not in known:   # read, in no manifest: F1 outside an installer, F1i inside one
                i = pids[e["pid"]].get("child") or pids[e["pid"]]["inst"]
                gone.setdefault(path, collections.defaultdict(set))["F1i" if i else "F1"].add(phase_of(e["t"], p))
            elif e["kind"] == "exec" and path not in known or e["kind"] == "map" and (path not in known or e.get("deleted")):
                gone.setdefault(path, collections.defaultdict(set))["F3" if e["kind"] == "exec" else "F2"].add(phase_of(e["t"], p))
    res["gone"] = gone
    res["fetchy"] = res["fetchy"]
    res["exec_paths"] = sorted(path for path, evs in ev.items() if any(e["kind"] == "exec" for e in evs))
    return res


def fetchy(o, p):
    seen, out, ts = set(), [], []
    for e in jl(o / "open.jsonl"):
        if e["kind"] != "exec": continue
        argv = e.get("argv", "")
        if HARNESS.search(argv): continue
        base = os.path.basename(e["path"])
        hit = (FETCHY.search(NOT_AN_UPDATE.sub("", argv)) and argv[:200]) or \
              (base in FETCH_BIN and (argv[:200] or f"{e['path']} (argv empty)"))
        if hit and (ph := phase_of(e["t"], p), hit) not in seen:
            seen.add((ph, hit)); out.append((ph, hit)); ts.append(e["t"] - p["session-start"])
    return out, ts


def key_file(r):
    """the downloaded code file in use at the restart with the highest class, then the largest; only when a newer version runs"""
    if r["versions"].get("restart") == r["cell"].get("version"): return None
    fs = [f for f in r["files"] if f["origin"] == "downloaded" and any("restart" in v for v in f["use"]["certain"].values())]
    return max(fs, key=lambda f: (-CLS_ORDER.index(f["cls"]), f["size"]), default=None)


def timeline(r):
    s0 = r["phases"]["session-start"]; L = []
    for (ph, a), t in zip(r["fetchy"], r["fetchy_t"]):
        if FETCHY.search(NOT_AN_UPDATE.sub("", a)): L.append(f"first exec naming an install or fetch: {t:+.1f} s ({ph}): {a[:100]}"); break
    else: L.append("no exec event names an install (argv is missing in many events, so this is not evidence)")
    big = [f"{t:+.0f} s {h} {d / 1e6:.1f} MB" for t, h, d in r["big_conns"]]
    L.append("connections with 1 MB or more down (start, host, size): " + ("; ".join(big) if big else "none"))
    k = key_file(r)
    if k is None: L.append(f"no newer version at the restart (prints {r['versions'].get('restart')}): nothing in place"); return L
    st = {n: r["phases"][f"manifest-{n}"] - s0 for n in ("pre", "idle", "end")}
    w = f"; an installer opened it first at {k['write_t'] - T0(r):+.1f} s" if k["write_t"] else ""
    L.append(f"new version in place: {os.path.basename(k['path'])} absent or older at manifest pre ({st['pre']:+d} s), "
             f"present at manifest {'idle' if k['i'] == 1 else 'end'} ({st['idle' if k['i'] == 1 else 'end']:+d} s){w}")
    L.append(f"new version first used at the restart: {k['use']['first_restart'] - T0(r):+.1f} s ({k['cls']}, {k['path'].split('/')[-1]})")
    return L


def T0(r): return r["phases"]["session-start"]


def watched(r):
    w = r["watch"]
    return ", ".join(f"{k} {v} s" for k, v in w.items() if v is not None)


def report(r):
    c = r["cell"]
    print(f"# {r['run']}: {c.get('tool')} {c.get('mode')} idle={c.get('idle')} start version {c.get('version')}")
    if r["mode_note"]: print(f"mode: read as `{r['mode']}`: {r['mode_note']}")
    if r["state"] != "ok":
        print(f"RESULT: {r['state'].upper()}; nothing is concluded from this run (not 'none'):")
        for w in r["reasons"]: print("  -", w)
        return 2
    p = r["phases"]
    print("phases:", " ".join(f"{k}={v - p['session-start']:+d}s" for k, v in sorted(p.items(), key=lambda x: x[1])))
    print("versions:", r["versions"])
    print("time watched:", watched(r))
    print("timeline (relative to session start):")
    for l in timeline(r): print("  " + l)
    print("screen lines naming an update or install (escape codes removed, otherwise verbatim; the screen files carry no times):")
    for n, (size, ls) in r["screen"].items(): print(f"  {n}.txt ({size} B): " + (" | ".join(ls) if ls else "none matched"))
    if r["net"] is None: print("bytes over the network: not available (no net.jsonl)")
    else: print("bytes over the network, closed connections (phase: n, B up, B down): " + "; ".join(f"{k} {v[0]}, {v[1]}, {v[2]}" for k, v in sorted(r["net"].items())))
    print("size on disk after unpacking, all new files under ~ and /tmp, by origin: " + ", ".join(
        f"{o} {sum(v for (oo, _), v in r['bytes'].items() if oo == o) / 1e6:.1f} MB" for o in sorted({k[0] for k in r["bytes"]})))
    print("connections (phase, host: n, ok, B up, B down; failures by outcome):")
    for (ph, host), (n, ok, up, down, bad) in sorted(r["conns"].items()):
        print(f"  {ph:8} {host}: {n}, {ok}, {up}, {down}" + (f"; failed {dict(bad)}" if bad else ""))
    print(f"exec events: {r['n_exec']}, of them without argv: {r['n_noargv']}; processes with an exec event: "
          f"{r['n_pids_exec']}, of them with no argv in any: {r['n_pids_noargv']}")
    print("exec events naming an installer or fetcher (positive evidence only):")
    for ph, a in r["fetchy"]: print(f"  {ph:8} {a}")
    if not r["fetchy"]: print("  nothing named in the logged argv; NOT evidence that nothing ran (see the count of events without argv)")
    print(f"baseline: {'usable' if r['baseline_ok'] else 'NOT usable: ' + r['baseline_why']}")
    rows, sizes = collections.Counter(), collections.Counter()
    for f in r["files"]:
        k = (f["origin"], f["cls"], "/".join(f["path"].split("/")[:5])); rows[k] += 1; sizes[k] += f["size"]
    print("new code files (origin, certain use, folder: files, bytes):")
    for k in sorted(rows): print(f"  {k[0]:10} {k[1]} {k[2]}: {rows[k]}, {sizes[k]}")
    if not rows: print("  no new code file")
    print("F1 counted only outside installer processes; reads by installer processes or their children (not F1): "
          f"{sum(f['use']['F1_installer'] for f in r['files'])}")
    print("each file that is F2/F3, has a possible class, was read by an installer's child or is 50 MB or more:")
    n = 0
    for f in sorted(r["files"], key=lambda f: f["path"]):
        if f["cls"] in ("F2", "F3") or f["maybe_cls"] or f["use"]["F1_installer"] or f["size"] >= 50 << 20:
            n += 1
            u = {k: sorted(v) for k, v in f["use"]["certain"].items()}
            m = {k: sorted(v) for k, v in f["use"]["maybe"].items()}
            print(f"  {f['origin']:10} {f['cls']} {f['size']:>10} {f['sha'][:16]} {f['path']} appeared:{f['appeared']}"
                  f"{' GONE-by-end' if f['gone'] else ''}{' vendor=' + f['vendor'] if f['vendor'] else ''} certain={u}"
                  + (f" read-by-installer-child={f['use']['F1_installer']}" if f["use"]["F1_installer"] else "")
                  + (f" POSSIBLE-ALSO={m} (content window not narrowed)" if m else ""))
    if not n: print("  none")
    print("code run, mapped or read that is in no manifest (or whose mapped inode was deleted; hash unknown); F1i = read in an installer's run:")
    print(f"new code files under /var/tmp or /dev/shm, listed apart and not counted above: {len(r['outside'])}")
    for f in r["outside"]: print(f"  {f['origin']} {f['size']} {f['sha'][:16]} {f['path']}")
    for path, d in sorted(r["gone"].items()): print(f"  {path} " + " ".join(f"{k}:{sorted(v)}" for k, v in d.items() if v))
    if not r["gone"]: print("  none")
    return 3 if any(f["origin"] == "unknown" for f in r["files"]) else 0


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("usage: evaluate.py <run dir> [<offline baseline run dir>]")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import integrity
    sys.exit(report(evaluate(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, integrity.vendor_checksums(sys.argv[1]))))
