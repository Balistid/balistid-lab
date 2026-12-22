# Existing tool: `npm cache verify`: it checks cached content against npm's own index, not against the registry; `npm audit
# signatures` needs a project and the registry's keys. This compares each registry tarball in a run's npm cache index
# with the registry's dist.integrity for that tarball, read from registry.npmjs.org on the host (no VM, nothing run).
# autofetch: python3 -I integrity.py <run dir> ...  For Claude Code runs it also prints the vendor manifest's
# linux-x64 checksums for 2.1.352 and 2.1.353 (from the guest's post phase) and whether gpg called them good.
import json, re, sys, urllib.request
from pathlib import Path

TGZ = re.compile(r"https://registry\.npmjs\.org/(?P<name>(@[^/]+/)?[^/]+)/-/[^/]+-(?P<ver>\d[^/]*)\.tgz$")
cache = {}


def registry_integrity(name, ver):
    if name not in cache:
        url = "https://registry.npmjs.org/" + name.replace("/", "%2f")
        req = urllib.request.Request(url, headers={"User-Agent": "lab-reader", "Accept": "application/vnd.npm.install-v1+json"})
        cache[name] = json.load(urllib.request.urlopen(req, timeout=120))
    v = cache[name]["versions"].get(ver)
    return v["dist"]["integrity"] if v else None


for run in map(Path, sys.argv[1:]):
    o = run / "out" / "o"
    print(f"# {run.name}")
    seen, n_ok, bad = set(), 0, []
    for f in sorted((o / "npm-index").rglob("*")) if (o / "npm-index").is_dir() else []:
        if not f.is_file(): continue
        for line in f.read_text(errors="replace").splitlines():
            try:
                e = json.loads(line.split("\t", 1)[1])
            except (IndexError, ValueError):
                continue
            m = TGZ.search(e.get("key", ""))
            if not m or e["key"] in seen or not e.get("integrity"): continue
            seen.add(e["key"])
            want = registry_integrity(m["name"], m["ver"])
            if want and e["integrity"].split()[0] == want: n_ok += 1
            else: bad.append((e["key"], e["integrity"][:40], (want or "not in registry")[:40]))
    print(f"  registry tarballs in npm's cache: {len(seen)}, sha512 as the registry lists: {n_ok}")
    for b in bad: print("  DIFFERS", *b)
    post = o / "post"
    if post.is_dir():
        for v in ("2.1.352", "2.1.353"):
            mf = post / f"{v}-manifest.json"
            if mf.exists():
                d = json.loads(mf.read_text())
                print(f"  claude {v} manifest linux-x64 checksum {d['platforms']['linux-x64']['checksum']}")
        g = (post / "gpg.txt").read_text() if (post / "gpg.txt").exists() else ""
        print("  gpg:", " ".join(re.findall(r"^== \S+|\[GNUPG:\] (?:GOODSIG|BADSIG|ERRSIG|VALIDSIG) \S+", g, re.M)) or "no result")
