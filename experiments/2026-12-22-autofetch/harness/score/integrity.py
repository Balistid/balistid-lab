# Existing tool: `npm cache verify`: it checks cached content against npm's own index, not against the registry; `npm audit
# signatures` needs a project and the registry's keys.
# autofetch, corrected integrity checks (replaces ../integrity.py; see NOTES.md N10, N11, N4).
# python3 -I integrity.py [--registry FILE | --online] <run dir> ...
#  - npm: every registry tarball in a run's npm cache index against the registry's dist.integrity. The registry comes
#    from FILE (npm packuments {name: {"versions": {ver: {"dist": {...}}}}}) or, with --online, from registry.npmjs.org;
#    with neither nothing is compared and the run is reported as not verified.
#  - Claude Code: the sha256 of each new ELF of 50 MB or more against the linux-x64 checksum of the vendor manifest of
#    the version it is (manifests of the run's post phase and ../claude-manifests/); the manifest signature with gpg only
#    when the vendor key is already in a finished run's output, in score/gnupg-tmp (never touches ~/.gnupg).
# Exit: 0 all verified and equal; 1 something differs; 3 something could not be verified.
import json, os, re, subprocess, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
B = HERE.parent
RUNS = B.parent / "results"
FPR = "31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE"   # the fingerprint the vendor's docs list (setup.md l. 541)
KEY = re.compile(r"^(?:.*:)?https://(?P<host>[^/]+)/(?P<name>(?:@[^/]+/)?[^/]+)/-/(?P<file>[^/]+)\.tgz$")


def tarball_of(key):
    """(host, package name, version) from an npm cache key; the version is what follows '<unscoped name>-'"""
    m = KEY.match(key)
    if not m: return None
    base = m["name"].split("/")[-1]
    if not m["file"].startswith(base + "-"): return None
    return m["host"], m["name"], m["file"][len(base) + 1:]


def entries(index):
    for f in sorted(index.rglob("*")):
        if not f.is_file(): continue
        for line in f.read_text(errors="replace").splitlines():
            try: yield json.loads(line.split("\t", 1)[1])
            except (IndexError, ValueError): continue


def online(name):
    req = urllib.request.Request("https://registry.npmjs.org/" + name.replace("/", "%2f"),
                                 headers={"User-Agent": "lab-reader", "Accept": "application/vnd.npm.install-v1+json"})
    return json.load(urllib.request.urlopen(req, timeout=120))


def check_npm(run, packuments=None, fetch=None):
    """dict: verified (bool), reason, n (distinct tarball entries), ok, differs, other_host, unlisted, no_integrity"""
    idx = Path(run) / "out" / "o" / "npm-index"
    if not idx.is_dir(): return {"verified": False, "reason": "npm-index is missing (the tool or layout has no npm cache): not verified"}
    if packuments is None and fetch is None: return {"verified": False, "reason": "no registry data given (--registry FILE or --online): not verified"}
    seen, r = set(), {"verified": True, "reason": "", "n": 0, "ok": 0, "differs": [], "other_host": [], "unlisted": [], "no_integrity": [], "conflict": []}
    got, cache = {}, dict(packuments or {})
    for e in entries(idx):
        key, integ = e.get("key", ""), e.get("integrity")
        t = tarball_of(key)
        if not integ: continue   # npm's tombstone for a removed entry
        if not t:
            if re.search(r"\.tgz$|/tar\.gz/|/tarball/", key): r["other_host"].append(key)   # a tarball of another form or host
            continue
        if (key, integ) in seen: continue
        seen.add((key, integ)); got.setdefault(key, set()).add(integ)
        host, name, ver = t
        if host != "registry.npmjs.org": r["other_host"].append(key); continue
        r["n"] += 1
        if name not in cache:
            if fetch is None: r["unlisted"].append((key, "package not in the registry data")); continue
            cache[name] = fetch(name)
        v = cache[name].get("versions", {}).get(ver)
        if v is None: r["unlisted"].append((key, "version not in the registry")); continue
        want = v.get("dist", {}).get("integrity")
        if not want: r["no_integrity"].append(key); continue
        if set(integ.split()) & set(want.split()): r["ok"] += 1
        else: r["differs"].append((key, integ[:40], want[:40]))
    r["conflict"] = [k for k, s in got.items() if len(s) > 1]
    if r["other_host"] or r["unlisted"] or r["no_integrity"]: r["verified"] = False; r["reason"] = "some tarballs could not be compared"
    return r


def vendor_manifests(run):
    """{version: manifest json path} from the run's post phase and ../claude-manifests/"""
    out = {}
    for d in (Path(run) / "out" / "o" / "post", B / "claude-manifests"):
        if d.is_dir():
            for f in sorted(d.glob("*-manifest.json")): out[f.name.split("-")[0]] = f
    return out


def vendor_checksums(run):
    """{linux-x64 sha256: version}"""
    return {json.loads(f.read_text())["platforms"]["linux-x64"]["checksum"]: v for v, f in vendor_manifests(run).items()}


def find_key(run):
    for f in [Path(run) / "out/o/post/claude-code.asc", *sorted(RUNS.glob("af-*/out/o/post/claude-code.asc"))]:
        if f.is_file(): return f
    return None


def gpg_check(run, mans):
    """{version: text}; 'signature not checked' when there is no key in any finished run's output or no gpg"""
    key = find_key(run)
    if key is None: return {v: "signature not checked (no vendor key in any run's output)" for v in mans}
    home = HERE / "gnupg-tmp"; home.mkdir(mode=0o700, exist_ok=True)
    env = {**os.environ, "GNUPGHOME": str(home)}
    try:
        subprocess.run(["gpg", "--batch", "--import", str(key)], env=env, capture_output=True, timeout=60)
        out = {}
        for v, f in mans.items():
            sig = f.with_name(f.name + ".sig")
            if not sig.exists(): out[v] = "signature not checked (no .sig file)"; continue
            s = subprocess.run(["gpg", "--batch", "--status-fd", "1", "--verify", str(sig), str(f)], env=env, capture_output=True, text=True, timeout=60).stdout
            if "[GNUPG:] BADSIG" in s: out[v] = "signature BAD"
            elif re.search(r"VALIDSIG \S+ .*\b" + FPR + r"\b|VALIDSIG " + FPR, s): out[v] = f"signature GOOD, primary key {FPR} (as in the vendor's docs)"
            elif "GOODSIG" in s: out[v] = "signature good but the key is not the one the docs list"
            else: out[v] = "signature not checked (gpg gave no verdict)"
        return out
    except (OSError, subprocess.SubprocessError) as ex:
        return {v: f"signature not checked ({type(ex).__name__})" for v in mans}


def check_claude(run, new_files):
    """new_files: [{path, sha, size, kind}]; each ELF of 50 MB or more against the manifest of the version it is"""
    mans = vendor_manifests(run)
    sums = {json.loads(f.read_text())["platforms"]["linux-x64"]["checksum"]: v for v, f in mans.items()}
    res = []
    for f in new_files:
        if f["kind"] != "elf" or f["size"] < 50 << 20: continue
        if f["sha"] in sums:
            res.append((f["path"], "OK", f"equals the linux-x64 checksum of manifest {sums[f['sha']]}")); continue
        v = re.search(r"/versions/(\d+\.\d+\.\d+)$", f["path"])
        if v and v[1] in mans: res.append((f["path"], "MISMATCH", f"manifest {v[1]} lists {json.loads(mans[v[1]].read_text())['platforms']['linux-x64']['checksum']}"))
        else: res.append((f["path"], "UNVERIFIED", f"no manifest for this binary's version (manifests held: {sorted(mans)})"))
    return mans, res


def worse(a, b):
    return 1 if 1 in (a, b) else max(a, b)


def main(argv):
    args, reg, fetch = [], None, None
    it = iter(argv)
    for a in it:
        if a == "--registry": reg = json.loads(Path(next(it)).read_text())
        elif a == "--online": fetch = online
        else: args.append(a)
    sys.path.insert(0, str(HERE)); import evaluate
    code = 0
    for run in map(Path, args):
        print(f"# {run.name}")
        st, why = evaluate.status(run, restart_needed=False)
        if st != "ok": print(f"  run is {st}: {'; '.join(why)}; not verified"); code = worse(code, 3); continue
        r = check_npm(run, reg, fetch)
        if r["verified"] is False and "n" not in r:
            print(f"  npm: {r['reason']}"); code = worse(code, 3)
        else:
            print(f"  npm tarballs from registry.npmjs.org: {r['n']}, sha512 as the registry lists: {r['ok']}")
            for b in r["differs"]: print("  DIFFERS", *b)
            for k in r["conflict"]: print("  CONFLICT two different sha512 recorded for", k)
            for k in r["other_host"]: print("  not checkable (other host):", k)
            for k, w in r["unlisted"]: print(f"  not checkable ({w}):", k)
            for k in r["no_integrity"]: print("  not checkable (registry lists no dist.integrity):", k)
            code = worse(code, 1 if r["differs"] or r["conflict"] else 3 if not r["verified"] else 0)
        if evaluate.cell_of(run / "out" / "o").get("tool") == "claude":
            contents = [c for c in evaluate.new_content(run, run / "out" / "o")[0]]
            mans, res = check_claude(run, contents)
            tags = evaluate.dist_tags(run)
            if tags and tags["latest"] not in mans: print(f"  npm latest at the boot was {tags['latest']}: no manifest of it is held")
            sig = gpg_check(run, mans)
            for v, f in sorted(mans.items()):
                print(f"  manifest {v}: linux-x64 {json.loads(f.read_text())['platforms']['linux-x64']['checksum'][:16]}..., {sig[v]}")
            for path, verdict, why in res: print(f"  {verdict} {path}: {why}")
            if not res: print("  no new ELF of 50 MB or more: no downloaded Claude Code binary to check")
            code = worse(code, 1 if any(x[1] == "MISMATCH" for x in res) else 3 if any(x[1] == "UNVERIFIED" for x in res) else 0)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
