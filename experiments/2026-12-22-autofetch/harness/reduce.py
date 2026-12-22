#!/usr/bin/env python3
# Existing tool: jq (https://jqlang.org): it filters one log at a time, but which events to keep depends on the three
# manifests and on the other events of the same process.
"""autofetch: the part of a raw run that score/evaluate.py reads, small enough for the repository.

  python3 -I reduce.py <raw run dir> <dist-tags.json or -> <VSTUPY.sha256 with the host's paths> <new dir>

Copied as they are: the small text files, the two recorded screens, maps.jsonl and net.jsonl. Reduced:
- manifests: rows whose content differs between the three manifests, and rows of a path a kept event names;
- open.jsonl: every exec; every event on a new code file, on Copilot's archives and on its staged binary; reads of
  code that is in no manifest; and each process's first, last and first installer-like event;
- proc.jsonl: per sample the time, and pid, parent and first three arguments of each process;
- npm-index: key and integrity of each entry;
- provenance.txt: without the line with the sum of the operator's deny file.
input-hashes.txt lists which of the changed files' sha256 are in the tarballs the VM was given."""
import json
import shutil
import sys
import tarfile
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "score"))
import evaluate as ev   # noqa: E402

COPIED = ("phases.txt", "cell.txt", "version.txt", "control.txt", "session-samples.txt", "rerun-samples.txt", "net-control.txt",
          "direct.txt", "FAIL.txt", "doctor-pre.txt", "doctor-restart.txt", "session.txt", "rerun.txt", "maps.jsonl")
STAGED = ("/copilot-release-asset-", "/.copilot-update-")
NAMES = ("pre", "idle", "end")


def kept_events(o, code, known):
    events = list(ev.jl(o / "open.jsonl")) if (o / "open.jsonl").exists() else []
    first, last, installer = {}, {}, {}
    for n, e in enumerate(events):
        first.setdefault(e["pid"], n)
        if e["t"] >= events[last.setdefault(e["pid"], n)]["t"]:
            last[e["pid"]] = n
        if ev.INSTALLER.search(e.get("argv0", "") + " " + e["exe"]):
            installer.setdefault(e["pid"], n)
    marks = {*first.values(), *last.values(), *installer.values()}
    return [e for n, e in enumerate(events) if n in marks or e["kind"] == "exec" or e["path"] in code
            or any(s in e["path"] for s in STAGED) or (e["kind"] == "read" and e["path"] not in known
                                                       and e["path"].startswith(ev.TRACKED) and e["path"].endswith(ev.CODE_EXT))]


def shipped(run, inputs):
    """sha256 of every file in the tarballs provenance.txt names"""
    where = {Path(p).name: p for _, p in (line.split(None, 1) for line in Path(inputs).read_text().splitlines())}
    out = set()
    for line in (run / "provenance.txt").read_text().splitlines():
        if ".tgz sha256" in line:
            with tarfile.open(where[line.split()[0]], "r:gz") as t:
                for m in t:
                    if m.isfile():
                        h, f = sha256(), t.extractfile(m)
                        for block in iter(lambda: f.read(1 << 20), b""):
                            h.update(block)
                        out.add(h.hexdigest())
    return out


def write_lines(path, lines):
    path.write_text("".join(f"{line}\n" for line in lines))


def main(run, tags, inputs, new):
    run, new = Path(run), Path(new)
    o, d = run / "out" / "o", new / "out" / "o"
    d.mkdir(parents=True)
    for name in COPIED:
        if (o / name).exists():
            shutil.copyfile(o / name, d / name)
    for name in ("net.jsonl", "INVALID.txt"):   # evaluate.py rejects a run by its INVALID.txt
        if (run / name).exists():
            shutil.copyfile(run / name, new / name)
    if tags != "-":
        shutil.copyfile(tags, new / "dist-tags.json")
    write_lines(new / "provenance.txt", [x for x in (run / "provenance.txt").read_text().splitlines() if not x.startswith("deny ")])

    man = {n: ev.manifest(o, n) for n in NAMES}
    known = set().union(*man.values())
    changed = {p for p in known if len({man[n].get(p) for n in NAMES}) > 1}
    code = {p for p in changed if any(p in man[n] and ev.is_code(p, man[n][p][2]) for n in NAMES)}
    events = kept_events(o, code, known)
    write_lines(d / "open.jsonl", [json.dumps(e) for e in events])
    maps = list(ev.jl(o / "maps.jsonl")) if (o / "maps.jsonl").exists() else []
    named = changed | {e["path"] for e in events + maps}
    for n in NAMES:
        if (o / f"manifest-{n}.tsv").exists():
            write_lines(d / f"manifest-{n}.tsv", [x for x in (o / f"manifest-{n}.tsv").read_text().splitlines() if x.split("\t", 4)[4] in named])
    if (o / "proc.jsonl").exists():
        write_lines(d / "proc.jsonl", [json.dumps({"t": s["t"], "procs": [{"pid": q["pid"], "ppid": q["ppid"], "args": q["args"][:3]}
                                                                         for q in s["procs"]]}) for s in ev.jl(o / "proc.jsonl")])
    if (o / "npm-index").is_dir():
        import integrity
        (d / "npm-index").mkdir()
        write_lines(d / "npm-index" / "entries", ["-\t" + json.dumps({"key": e.get("key", ""), "integrity": e.get("integrity")})
                                                  for e in integrity.entries(o / "npm-index")])
    sums = {man[n][p][0] for n in NAMES for p in changed if p in man[n]}
    write_lines(new / "input-hashes.txt", sorted(sums & shipped(run, inputs)))


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    main(*sys.argv[1:])
