# Existing tool: jq: it can filter one log at a time; nothing found that joins a proxy log, fanotify, /proc maps and file
# manifests by phase, so this script does (searched: osquery, sysdig, tracee - none run in the lab's image).
# autofetch: one run's reading. python3 -I vyhodnot.py <run dir> [<offline dry run dir of the same cell>]
# Prints: phases; connections by phase (host, bytes); versions at the start and the restart; processes the tool
# started that install or fetch (exec events whose command line names npm, curl, an installer or a shell -c); new or
# changed code files with origin (input tarball, offline baseline, or downloaded) and use: F0 written only, F1 read
# by a non-installer process, F2 mapped executable, F3 executed. Terms as in PREDIKCE.md.
import collections, gzip, hashlib, io, json, os, re, sys, tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE_EXT = (".js", ".mjs", ".cjs", ".node", ".so")
INSTALLER = re.compile(r"(^|/)(npm|npm-cli\.js|npx|tar|cp|install\.cjs|postinstall\.mjs)( |$)|npm install|arborist")
FETCHY = re.compile(r"npm(-cli\.js)? (i|install|update|add)\b|curl |wget |install\.sh|\bsh -s\b|\bbash -s\b|upgrade|update")
HARNESS = re.compile(r"export HOME=/home/dev PATH=|/dev/tcp/|ctypes\.CDLL\('/home/dev/ctl-")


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
    m = {}
    f = o / f"manifest-{name}.tsv"
    if not f.exists(): return m
    for line in f.read_text().splitlines():
        sha, size, mode, kind, path = line.split("\t", 4)
        m[path] = (sha, int(size), kind)
    return m


def is_code(path, kind):
    return kind in ("elf", "script") or path.endswith(CODE_EXT)


def input_hashes(run):
    """sha256 of every file inside the run's input tarballs (named in provenance, found by name in VSTUPY.sha256)"""
    where = {}
    for line in (HERE / "VSTUPY.sha256").read_text().splitlines():
        sha, path = line.split(None, 1)
        where[os.path.basename(path)] = path
    names = [l.split()[0] for l in (run / "provenance.txt").read_text().splitlines() if l.endswith(tuple("0123456789abcdef")) and ".tgz sha256" in l]
    out = set()
    for n in names:
        with tarfile.open(where[n], "r:gz") as t:
            for m in t:
                if m.isfile():
                    out.add(hashlib.sha256(t.extractfile(m).read()).hexdigest())
    return out


def new_files(o, end="end"):
    pre, last = manifest(o, "pre"), manifest(o, end)
    return {p: v for p, v in last.items() if p not in pre or pre[p][0] != v[0]}


def main():
    run = Path(sys.argv[1]); o = run / "out" / "o"
    base = Path(sys.argv[2]) / "out" / "o" if len(sys.argv) > 2 else None
    p = phases(o)
    print(f"# {run.name}: {(o / 'cell.txt').read_text().strip()}")
    print("phases:", " ".join(f"{k}={v - p['session-start']:+d}s" for k, v in sorted(p.items(), key=lambda x: x[1])))
    # connections
    conns = collections.defaultdict(lambda: [0, 0, 0])
    if (run / "net.jsonl").exists():
        for line in (run / "net.jsonl").read_text().splitlines():
            e = json.loads(line)
            k = (phase_of(e["t"], p), e.get("name") or e.get("outcome", "?"))
            conns[k][0] += 1; conns[k][1] += e.get("up", 0); conns[k][2] += e.get("down", 0)
    print("connections (phase, host: n, B up, B down):")
    for (ph, host), (n, up, down) in sorted(conns.items()):
        print(f"  {ph:8} {host}: {n}, {up}, {down}")
    # versions
    print("versions:", " | ".join(l for l in (o / "version.txt").read_text().splitlines() if l.strip()))
    # exec events that install or fetch
    events = [json.loads(l) for l in (o / "open.jsonl").read_text().splitlines()]
    print("exec events that install or fetch (phase, argv):")
    seen = set()
    for e in events:
        if e["kind"] == "exec" and FETCHY.search(e.get("argv", "")) and not HARNESS.search(e["argv"]):
            k = (phase_of(e["t"], p), e["argv"][:200])
            if k not in seen:
                seen.add(k); print(f"  {k[0]:8} {k[1]}")
    # new code files
    inputs = input_hashes(run)
    baseline = {v[0] for v in new_files(base).values()} if base else set()
    reads, execs = collections.defaultdict(set), collections.defaultdict(set)
    for e in events:
        if e["kind"] == "exec":
            execs[e["path"]].add(phase_of(e["t"], p))
        elif e["kind"] == "read" and not INSTALLER.search(e.get("argv0", "") + " " + e["exe"]):
            reads[e["path"]].add(phase_of(e["t"], p))
    maps = collections.defaultdict(set)
    if (o / "maps.jsonl").exists():
        for line in (o / "maps.jsonl").read_text().splitlines():
            e = json.loads(line); maps[e["path"]].add(phase_of(e["t"], p))
    rows = collections.Counter(); sizes = collections.Counter(); detail = []
    for path, (sha, size, kind) in sorted(new_files(o).items()):
        if not is_code(path, kind) or path.startswith("/home/dev/ctl-"): continue
        origin = "input" if sha in inputs else ("baseline" if sha in baseline else "downloaded")
        use = "F3" if path in execs else "F2" if path in maps else "F1" if path in reads else "F0"
        top = "/".join(path.split("/")[:5])
        rows[(origin, use, top)] += 1; sizes[(origin, use, top)] += size
        if use in ("F2", "F3") or size >= 50 << 20:
            detail.append(f"  {origin:10} {use} {size:>10} {sha[:16]} {path} "
                          f"{sorted(execs.get(path, set()) | maps.get(path, set()) | reads.get(path, set()))}")
    print(f"new or changed code files (origin, use, folder: files, bytes){'' if base else ' [no offline baseline given]'}:")
    for k in sorted(rows):
        print(f"  {k[0]:10} {k[1]} {k[2]}: {rows[k]}, {sizes[k]}")
    print("each F2/F3 file and each code file of 50 MB or more:")
    print("\n".join(detail) or "  none")


if __name__ == "__main__":
    main()
