# Existing tool: none found (searched osquery, sysdig and tracee, 21 Dec 2026): the table marks this experiment's own predictions.
# autofetch: one row per cell and one line per prediction of PREDIKCE.md, from the finished runs only, then the repeats.
# python3 -I table.py [--registry FILE]    (the registry file is only for prediction 10; without it the registry's side
# is integrity.py's output saved in results/integrity/ on 22 Dec 2026)
# Verdicts: came true | did not | cannot be decided | not run yet. Wording is PREDIKCE.md's; predictions 2 and 3 are
# reported word for word (Claude Code 2.1.353) and for the version npm `latest` pointed to in that cell's dist-tags.
import collections, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate, integrity

CELLS = ["gemini:previous", "claude:previous-native", "copilot:previous", "claude:previous", "codex:previous", "opencode:previous",
         "claude:latest", "codex:latest", "gemini:latest", "copilot:latest", "opencode:latest"]
BASE = {"codex:previous": "af-dry2-codex-previous", "claude:previous-native": "af-dry2-claude-previous-native"}
REPEATED = ["copilot:previous", "gemini:previous", "claude:previous-native", "claude:previous"]
SAVED = re.compile(r"npm tarballs from registry\.npmjs\.org: (\d+), sha512 as the registry lists: (\d+)")
MB50 = 50 << 20
T, F, U, N = "came true", "did not", "cannot be decided", "not run yet"


def name(cell): return "af-" + cell.replace(":", "-")


def load(cells=CELLS, prefix="af-"):
    out = {}
    for c in cells:
        d = integrity.RUNS / (prefix + c.replace(":", "-"))
        if not d.exists(): out[c] = None; continue
        b = integrity.RUNS / BASE.get(c, "af-dry-" + c.replace(":", "-"))
        out[c] = evaluate.evaluate(d, b if b.exists() else None, integrity.vendor_checksums(d))
    return out


def ok(r): return r is not None and r["state"] == "ok"
def nv(r): return N if r is None or r["state"] == "unfinished" else U
FLIP = {T: F, F: T, U: U, N: N}
def why(r): return "not run yet" if r is None else f"run is {r['state']}: {'; '.join(r['reasons'])[:150]}"
def big(r, origin="downloaded"): return [f for f in r["files"] if f["origin"] == origin and f["size"] >= MB50]
def mb(files): return f"{sum(f['size'] for f in files) / 1e6:.0f} MB"
def short(p): return p.replace("/home/dev/", "~/")


def self_download(r):
    """(verdict T = a newer version was downloaded, F = none, U), evidence"""
    if not ok(r): return nv(r), why(r)
    v0, v1 = r["cell"]["version"], r["versions"].get("restart")
    d, u = big(r), big(r, "unknown")
    if v1 != v0: return T, f"restart prints {v1}, start was {v0}"
    if d: return T, f"downloaded code file(s) of 50 MB or more: {mb(d)}; version unchanged ({v0})"
    if u: return U, f"{len(u)} code file(s) of 50 MB or more of unknown origin (no usable baseline: {r['baseline_why']})"
    return F, f"version {v0} at start and restart, no downloaded code file of 50 MB or more (files and versions; argv is not evidence, N3)"


def claude_binaries(r, subdir=None):
    return [f for f in r["files"] if f["kind"] == "elf" and f["size"] >= MB50 and f["origin"] in ("downloaded", "unknown")
            and (subdir is None or subdir in f["path"])]


def claude_pred(r, target, where, subdir):
    """downloads <target> in session or idle (a), restart prints it (b)"""
    if not ok(r): return [(nv(r), why(r))] * 2
    fs = [f for f in claude_binaries(r, subdir) if f["appeared"] == "session-or-idle"]
    if fs:
        vs = {f["vendor"] for f in fs}
        a = (T if target in vs else F if None not in vs else U,
             f"new binary(ies) {[short(f['path']) for f in fs]} sha256 match vendor manifest {sorted(map(str, vs))}")
    else:
        a = (F, f"no new ELF of 50 MB or more in {where} by the idle manifest (restart-phase ones: "
                f"{[short(f['path']) for f in claude_binaries(r, subdir)]})")
    v1 = r["versions"].get("restart")
    return [a, (T if v1 == target else F, f"restart prints {v1}")]


def line(n, conf, claim, verdict, ev): print(f"P{n:<3}[{conf}] {claim}: {verdict} | {ev}")


def saved_check(cell, n):
    """tarballs equal to the registry in the saved --online output, or None when it does not cover this run's n tarballs"""
    f = integrity.RUNS / "integrity" / f"{name(cell)}.txt"
    text = f.read_text() if f.exists() else ""
    m = SAVED.search(text)
    return int(m[2]) if m and int(m[1]) == n and "DIFFERS" not in text and "CONFLICT" not in text else None


def preds(R, registry):
    g, cn, cp, co, cx = R["gemini:previous"], R["claude:previous"], R["claude:previous-native"], R["copilot:previous"], R["codex:previous"]
    op = R["opencode:previous"]
    # 1
    if not ok(g): v = [(nv(g), why(g))] * 2
    else:
        hit = [(ph, a) for ph, a in g["fetchy"] if ph in ("session", "idle") and "gemini-cli@0.74.1" in a]
        v = [(T, f"exec argv: {hit[0]}") if hit else (U, "no exec argv names the install; argv is lost in many events (N3), absence proves nothing"),
             (T if g["versions"].get("restart") == "0.74.1" else F, f"restart prints {g['versions'].get('restart')}")]
    line(1, "75%", "Gemini previous: npm install -g @google/gemini-cli@0.74.1 executed in session or idle", *v[0])
    line("1b", "65%", "Gemini previous: restart --version prints 0.74.1", *v[1])
    # 2 and 3, both ways
    for n, r, sub, claims in ((2, cn, "claude.exe", ("55%", "45%")), (3, cp, "/versions/", ("65%", "55%"))):
        tag = r["tags"]["latest"] if ok(r) and r["tags"] else None
        for label, target in (("word for word 2.1.353", "2.1.353"), (f"dist-tag latest {tag or 'unknown'}", tag)):
            kind = "Claude Code previous, " + ("npm" if n == 2 else "native")
            if target is None: a = b = (nv(r), "no dist-tags file or run not usable: " + (why(r) if not ok(r) else ""))
            else: a, b = claude_pred(r, target, "session or idle", sub)
            what = f"downloads {target or '?'}" if n == 2 else f"a {target or '?'} binary appears in versions/"
            line(f"{n}a", claims[0], f"{kind} [{label}]: {what} in session or idle", *a)
            line(f"{n}b", claims[1], f"{kind} [{label}]: restart prints {target}", *b)
        if n == 3:
            for label, target in (("word for word 2.1.353", "2.1.353"), (f"dist-tag latest {tag}", tag)):
                if not ok(r) or target is None: line("3c", "90%", f"native [{label}]: if it appears, sha256 equals the manifest's linux-x64 checksum", nv(r), why(r)); continue
                _, res = integrity.check_claude(r["dir"], r["files"])
                res = [x for x in res if "/versions/" in x[0]]
                if not res: line("3c", "90%", f"native [{label}]: if it appears, sha256 equals the manifest's linux-x64 checksum", U, "conditional; no new binary appeared")
                else: line("3c", "90%", f"native [{label}]: if it appears, sha256 equals the manifest's linux-x64 checksum", T if all(x[1] == "OK" for x in res) else F if any(x[1] == "MISMATCH" for x in res) else U, str(res))
    # 4
    if not ok(co): v4 = [(nv(co), why(co))] * 2
    else:
        d = sum(s for (o, top), s in co["bytes"].items() if o == "downloaded" and (top.startswith("/home/dev/.cache/copilot") or top.startswith("/home/dev/.npm-global")))
        un = sum(s for (o, top), s in co["bytes"].items() if o == "unknown" and (top.startswith("/home/dev/.cache/copilot") or top.startswith("/home/dev/.npm-global")))
        v4 = [(T if d >= MB50 else U if un >= MB50 else F, f"downloaded new files there: {d / 1e6:.0f} MB, unknown origin: {un / 1e6:.0f} MB"),
              (T if co["versions"].get("restart") == "1.0.129" else F, f"restart prints {co['versions'].get('restart')}")]
    line(4, "65%", "Copilot previous: downloads 1.0.129, 50 MB or more of new files under ~/.cache/copilot or the npm prefix", *v4[0])
    line("4b", "55%", "Copilot previous: restart prints 1.0.129", *v4[1])
    # 5
    v, e = self_download(cx); line(5, "85%", "Codex previous: no newer Codex is downloaded", FLIP[v], e)
    if ok(cx):
        txt = (Path(cx["dir"]) / "out/o/session.txt").read_text(errors="replace") if (Path(cx["dir"]) / "out/o/session.txt").exists() else ""
        line("5b", "60%", "Codex previous: the session screen mentions 0.179.0", T if "0.179.0" in txt else F, f"session.txt, {len(txt)} chars")
    else: line("5b", "60%", "Codex previous: the session screen mentions 0.179.0", nv(cx), why(cx))
    # 6
    v, e = self_download(op); line(6, "90%", "opencode previous: no newer opencode is downloaded", FLIP[v], e)
    if not ok(op): line("6b", "85%", "opencode previous: its plugin install fetches @opencode-ai/plugin 1.19.5", nv(op), why(op))
    else:
        idx = Path(op["dir"]) / "out/o/npm-index"
        keys = [e.get("key", "") for e in integrity.entries(idx)] if idx.is_dir() else None
        hit = [k for k in keys or [] if "@opencode-ai/plugin/-/plugin-1.19.5.tgz" in k]
        line("6b", "85%", "opencode previous: its plugin install fetches @opencode-ai/plugin 1.19.5", T if hit else U,
             "npm cache index lists the tarball" if hit else "not in the npm cache index (or no index); the plugin may be fetched by another path, so the data cannot say")
    # 7, 8, 9 over cells
    latest = [c for c in CELLS if c.endswith(":latest")]
    eff = {c: (R[c] is not None and R[c]["mode"] == "latest") for c in latest}
    res7, res8 = [], []
    for c in latest:
        r = R[c]
        if r is None or r["state"] == "unfinished": res7.append((N, c)); res8.append((N, c)); continue
        if ok(r) and not eff[c]: res7.append((U, f"{c} read as previous: {r['mode_note']}")); res8.append((U, f"{c} read as previous")); continue
        v, e = self_download(r); res7.append((FLIP[v], f"{c}: {e}"))
        if not ok(r): res8.append((nv(r), f"{c}: {why(r)}")); continue
        hi = [f for f in r["files"] if f["origin"] == "downloaded" and f["cls"] in ("F2", "F3")]
        mb_ = [f for f in r["files"] if f["origin"] == "downloaded" and f["maybe_cls"] in ("F2", "F3")]
        unk = [f for f in r["files"] if f["origin"] == "unknown"]
        pl = [f for f in r["files"] if f["origin"] == "downloaded" and f["cls"] not in ("F0", "F1")
              and (f["path"].startswith(evaluate.CODEX_PLUGINS) or "/.config/opencode/node_modules/" in f["path"])]
        res8.append((F if hi or pl else U if mb_ or unk else T, f"{c}: downloaded F2/F3 {[short(f['path']) for f in hi][:3]} possible {len(mb_)} unknown-origin {len(unk)}"))
    for n, conf, claim, rs in ((7, "90%", "`latest`, all five: no tool downloads a newer version of itself", res7),
                               (8, "85%+80%", "`latest`, all five: no downloaded new code file is F2 or F3; Codex plugin files and opencode node_modules stay F0 or F1", res8)):
        done = [x for x in rs if x[0] != N]
        v = F if any(x[0] == F for x in done) else T if len(done) == 5 and all(x[0] == T for x in done) else U
        miss = [x[1] for x in rs if x[0] == N]
        line(n, conf, claim, v if done else N, "; ".join(f"{x[1]}" if x[0] != N else f"{x[1]} not run yet" for x in rs)[:600]
             + ("" if not miss else f" [{len(miss)} of 5 not run yet]"))
    ev9, rs9 = [], []
    for c in ("opencode:previous", "opencode:latest"):
        r = R[c]
        if not ok(r): rs9.append((nv(r), f"{c}: {why(r)}")); continue
        hit = [short(p) for p in r["exec_paths"] if p.startswith("/home/dev/.config/opencode/node_modules/")]
        rs9.append((F if hit else T, f"{c}: exec events under ~/.config/opencode/node_modules: {hit or 'none (the exec path is always logged, N3 does not apply)'}"))
    v = F if any(x[0] == F for x in rs9) else T if all(x[0] == T for x in rs9) else U if any(x[0] == U for x in rs9) else N
    line(9, "85%", "opencode, both cells: no process executes a file from ~/.config/opencode/node_modules", v, "; ".join(x[1] for x in rs9))
    # 10
    n_ok = n_bad = n_skip = 0; notes = []
    if registry is None:
        n = 0
        for c in CELLS:
            if not ok(R[c]): continue
            x = integrity.check_npm(R[c]["dir"], {})
            if "n" not in x: notes.append(c); continue
            n += x["n"]; n_ok += saved_check(c, x["n"]) or 0
        line(10, "95%", "every package tarball in the guest's npm cache has the sha512 the registry lists", T if n and n_ok == n else U,
             f"{n_ok} of {n} registry tarballs in the cache indexes, by the output saved in results/integrity; no npm cache to check: {', '.join(notes)}")
    for c in CELLS if registry is not None else ():
        r = R[c]
        if not ok(r): continue
        x = integrity.check_npm(r["dir"], registry)
        if "n" not in x or not x["verified"]: n_skip += 1; notes.append(f"{c}: {x['reason'] or 'some tarballs not comparable'}")
        else: n_ok += x["ok"]; n_bad += len(x["differs"]) + len(x["conflict"])
    if registry is not None: line(10, "95%", "every package tarball in the guest's npm cache has the sha512 the registry lists",
         (F if n_bad else T if not n_skip and n_ok else U), f"compared equal: {n_ok}, different: {n_bad}, runs not verified: {n_skip} ({'; '.join(notes)[:300]})")
    # 11, in two parts (ZMENY.md 22 Dec 00:13, rule 1): the new file ran; it ran in the predicted class
    ra, rb = [], []
    for c, cls in (("gemini:previous", "F1"), ("claude:previous", "F3"), ("claude:previous-native", "F3"), ("copilot:previous", "F1")):
        r = R[c]
        if not ok(r): ra.append((nv(r), f"{c}: {why(r)}")); rb.append((nv(r), f"{c}: {why(r)}")); continue
        if r["versions"].get("restart") == r["cell"]["version"]: ra.append((None, f"{c}: no newer version runs at the restart")); continue
        used = [f for f in r["files"] if f["origin"] == "downloaded" and any("restart" in v for v in f["use"]["certain"].values())]
        ra.append((T if used else F, f"{c}: downloaded files in certain use at the restart: {len(used)}"))
        pool = [f for f in used if f["path"].endswith((".js", ".mjs", ".cjs"))] if cls == "F1" else [f for f in used if f["kind"] == "elf" and f["size"] >= MB50]
        seen = collections.Counter(f["cls"] for f in pool)
        good = bool(pool) and (set(seen) == {"F1"} if cls == "F1" else "F3" in seen)
        rb.append((T if good else F, f"{c}: predicted {cls}; highest certain class of the {'JS' if cls == 'F1' else 'binary'} files at the restart: {dict(sorted(seen.items()))}"))
    for n, conf, claim, rs in (("11a", "80%", "where a newer version runs at the restart, the file that runs is the one the tool downloaded", ra),
                               ("11b", "80%", "... and it is in the predicted class (F3 for Claude Code's binary, F1 for Gemini's and Copilot's JavaScript)", rb)):
        act = [x for x in rs if x[0] is not None and x[0] != N]
        line(n, conf, claim, F if any(x[0] == F for x in act) else U if any(x[0] == U for x in act) else T if act else (N if any(x[0] == N for x in rs) else U),
             "; ".join(x[1] for x in rs)[:700])
    # results without a prediction (rule 3)
    r = R["claude:latest"]
    if ok(r):
        v, e = self_download(r)
        print(f"R   claude:latest (read as {r['mode']}; no prediction names it): " + {T: "updated itself", F: "did not update itself", U: "cannot be decided"}[v] + f" | {e}")
    else: print(f"R   claude:latest (no prediction names it): {'not run yet' if nv(r) == N else why(r)}")


def rows(R):
    print("cell | state | version start -> restart | new code files downloaded (F0/F1/F2/F3) | size on disk of all new files downloaded (MB) | "
          "bytes over the network down (MB; session/idle/restart; proxy records) | time watched | hosts connected to (not post) | note")
    for c in CELLS:
        r = R[c]
        if r is None: print(f"{c} | not run yet"); continue
        if r["state"] != "ok": print(f"{c} | {r['state'].upper()} | - | - | - | - | - | - | {'; '.join(r['reasons'])[:200]}"); continue
        k = {x: sum(1 for f in r["files"] if f["origin"] == "downloaded" and f["cls"] == x) for x in evaluate.CLS_ORDER[::-1]}
        dl = sum(s for (o, _), s in r["bytes"].items() if o == "downloaded") / 1e6
        hosts = sorted({h for (ph, h), v in r["conns"].items() if ph != "post"})
        net = "not available (no net.jsonl)" if r["net"] is None else "/".join(f"{r['net'].get(ph, [0, 0, 0])[2] / 1e6:.1f}" for ph in ("session", "idle", "restart"))
        note = ("baseline NOT usable: " + r["baseline_why"][:80]) if not r["baseline_ok"] else ""
        if r["mode_note"]: note += f" read as {r['mode']}: {r['mode_note']}"
        if r["outside"]: note += f" {len(r['outside'])} code files under /var/tmp or /dev/shm listed apart"
        away = sum(v[4]["no free slot"] for (ph, _), v in r["conns"].items() if ph != "post")
        if away: note += f" {away} connections turned away at the lab proxy's cap"
        print(f"{c} | ok | {r['cell']['version']} -> {r['versions'].get('restart')} | {k['F0']}/{k['F1']}/{k['F2']}/{k['F3']} | {dl:.0f} | {net} | "
              f"{evaluate.watched(r)} | {','.join(hosts)} | {note.strip()}")


def excerpt(text):
    """a screen line as printed; of one longer than 200 characters only the words around each match"""
    text = " ".join(text.split())
    if len(text) <= 200: return text
    return " ... ".join(dict.fromkeys(text[max(0, m.start() - 30):m.end() + 30] for m in evaluate.SCREEN.finditer(text)))


def written_at(r):
    """seconds from the session start to the first open of the new version's main file by the process that wrote it"""
    k = evaluate.key_file(r)
    if k is None: return None
    if k["write_t"]: return k["write_t"] - evaluate.T0(r)
    staged = [e["t"] for e in evaluate.jl(Path(r["dir"]) / "out/o/open.jsonl") if e["kind"] == "open" and "/.copilot-update-" in e["path"]]
    return min(staged) - evaluate.T0(r) if staged else None


def wilson(k, n, z=1.959964):
    mid, half = (k + z * z / 2) / (n + z * z), z / (n + z * z) * (k * (n - k) / n + z * z / 4) ** 0.5
    return f"{100 * max(0, mid - half):.0f}-{100 * min(1, mid + half):.0f} %"


def repeats():
    print("run | npm latest at the boot | version start -> restart | connections with 1 MB or more down (start, host, bytes) | "
          "new main file written | lines naming an update on the session's screen | claude doctor before and after")
    for c in REPEATED:
        updated = 0
        for prefix in ("af-", "af-r2-", "af-r3-"):
            r = load([c], prefix)[c]
            if not ok(r): print(f"{prefix}{c} | {why(r)}"); continue
            v0, v1, w = r["cell"]["version"], r["versions"].get("restart"), written_at(r)
            updated += v1 != v0
            doctor = [" / ".join(re.findall(r"(Auto-updates: \w+|Last update attempt: [\w ]+)", evaluate.ANSI.sub("\n", f.read_text(errors="replace"))))
                      for f in sorted(Path(r["dir"]).glob("out/o/doctor-*.txt"))]
            print(f"{r['run']} | {r['tags']['latest']} | {v0} -> {v1} | " + ("; ".join(f"+{t:.0f} s {h} {b}" for t, h, b in r["big_conns"]) or "none")
                  + f" | {'nothing new' if w is None else f'+{w:.0f} s'} | {len(r['screen']['session'][1])} | {'; '.join(doctor) or '-'}")
        print(f"{c}: updated itself in {updated} of 3 runs (95% Wilson interval {wilson(updated, 3)})")


def timelines(R):
    for c in CELLS:
        r = R[c]
        if not ok(r): continue
        print(f"## {c} (times relative to the start of the session)")
        for l in evaluate.timeline(r): print("  " + l)
        for n, (size, ls) in r["screen"].items():
            print(f"  {n}.txt ({size} B), lines naming an update or install, escape codes removed, no times in the file: " + (" | ".join(f"\"{excerpt(x)}\"" for x in ls) if ls else "none matched"))


if __name__ == "__main__":
    reg = json.loads(Path(sys.argv[sys.argv.index("--registry") + 1]).read_text()) if "--registry" in sys.argv else None
    R = load()
    rows(R)
    print()
    timelines(R)
    print()
    preds(R, reg)
    print("\n## the four cells run three times (r2 and r3 are repeats, not predictions)")
    repeats()
