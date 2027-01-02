# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
# Existing tool: cooldownlint and DepsGuard check that the setting is there or what this computer has; their READMEs do not say that they read which npm each CI job gets (2 Jan 2027)
"""Where does your project use an npm that ignores `min-release-age`? Reads files only: no network, runs nothing, changes nothing.

    python3 check.py path/to/your/project

It lists what it finds. It cannot prove that the rest is fine. Exit code 1 when a line starts with OFF or LOOK."""
import os, re, sys  # noqa: E401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "harness", "survey"))
import classify as C  # noqa: E402

READ = {".npmrc", "package.json", ".nvmrc", ".node-version", ".tool-versions", "mise.toml", ".mise.toml", "action.yml", "action.yaml", "pnpm-workspace.yaml", "bunfig.toml", ".yarnrc.yml"}
LOCKS = {"package-lock.json": "npm", "npm-shrinkwrap.json": "npm", "pnpm-lock.yaml": "pnpm", "yarn.lock": "Yarn", "bun.lock": "Bun", "bun.lockb": "Bun"}
OWN = {"pnpm": ("pnpm-workspace.yaml", "minimumReleaseAge"), "Yarn": (".yarnrc.yml", "npmMinimalAgeGate"), "Bun": ("bunfig.toml", "minimumReleaseAge")}
SKIP = {"node_modules", ".git", "vendor", "dist", "fixtures", "__fixtures__"}
UPDATE = {"update", "up", "upgrade", "udpate"}
SAY = {"named": "picks a version now, and nothing checks its age", "update": "picks new versions now, and nothing checks their age",
       "install": "nothing checks the age of what is not in the lockfile yet",
       "no lockfile": "there is no lockfile, so it picks versions now, and nothing checks their age",
       "ci": "takes the lockfile as it is, and no npm checks the age here. What counts is the npm that writes the lockfile",
       "node": "I recognize no install in this job, so look what it does with npm"}
LIMITS = """This lists what I found. It does not prove that the rest is protected. I cannot see laptops, other CI systems, or an install inside
a script or somebody else's action. And a .npmrc counts only for the project folder it is in, and in an image only if it is copied there."""


def read(root):
    """The few files that decide it. Of .npmrc only the lines about the age and engine-strict are kept, so a token in it is never shown."""
    files, real = {}, os.path.realpath(root)
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        rel = os.path.relpath(folder, root).replace(os.sep, "/")
        for name in names:
            path, full = name if rel == "." else f"{rel}/{name}", os.path.join(folder, name)
            if name in LOCKS:
                files[path] = None
            elif name in READ or "dockerfile" in name.lower() or (rel == ".github/workflows" and name.endswith((".yml", ".yaml"))):
                target = os.path.realpath(full)
                if not os.path.isfile(target) or not target.startswith(real + os.sep):
                    continue  # a broken link, a pipe, or a link out of the project
                try:
                    with open(target, encoding="utf-8", errors="replace") as f:
                        text = f.read()
                except OSError:
                    continue
                files[path] = C.filter_npmrc(text) + "".join(x + "\n" for x in re.findall(r"^\s*(engine-strict\s*=.*)$", text, re.M)) if name == ".npmrc" else text
    return files


def with_names(text, load=C.load_yaml):
    doc = load(text)
    for key, job in C.dct(C.dct(doc).get("jobs")).items():
        if isinstance(job, dict):
            job["name"] = key
    return doc


class Jobs(C.Repo):
    """The survey's reader, which also remembers where it was. Unlike the survey it keeps `npm install some-package` and `npm update`."""

    def __init__(self, files):
        super().__init__(files)
        self.seen, self.where, self.upgraded = [], "", set()

    def job(self, job, ctx):
        self.where = str(job.get("name", ""))
        super().job(job, ctx)

    def setup_node(self, w, env, ctx):
        super().setup_node(w, env, ctx)
        if env.node == "ign":
            self.seen.append((self.where, "", "node", "ign"))

    def run(self, script, env, ctx, wd="", conditional=False, docker=False):
        super().run(script, env, ctx, wd, conditional, docker)
        if env.upgraded == "app":
            self.upgraded.add(self.where)

    def install(self, v, t, sub, words, away, temps, docker, wd):
        named = any(w not in C.NOT_A_PACKAGE for w in words)
        if not away:
            self.seen.append((self.where, " ".join(t), "ci" if sub in C.CI_CMDS else "update" if sub in UPDATE else "named" if named else "install", v))


def installs(files):
    """(place, job, command, kind, verdict) for workflows and Dockerfiles; kind "?" for a file that cannot be read to the end."""
    flows = [p for p in files if p.startswith(".github/workflows/")]
    uses = {p: [q for q in flows if re.search(r"uses:\s*[\"']?\./" + re.escape(q) + r"\b", files[p] or "")] for p in flows}
    for p in sorted(flows):
        near, todo = {p}, [p]
        while todo:
            new = set(uses[todo.pop()]) - near
            near |= new
            todo += new
        done = set()
        try:
            repo = Jobs({k: t for k, t in files.items() if k not in flows or k in near})
            repo.workflows()
            done = repo.upgraded
            found = list(dict.fromkeys(repo.seen)) + [("", "", "?", "")] * any(not isinstance(e[0], str) for e in repo.events)
        except Exception:  # one odd file must not hide the findings in the others
            found = [("", "", "?", "")]
        done = done | {f[0] for f in found if f[2] not in ("node", "?") and f[3] == "ign"}
        yield from ((p.rsplit("/", 1)[-1], *f) for f in found if not (f[2] == "node" and f[0] in done))
    for p, text in sorted(files.items()):
        if text and "dockerfile" in p.rsplit("/", 1)[-1].lower():
            try:
                repo = Jobs(files)
                repo.where = "image"
                repo.dockerfile(re.sub(r"^(\s*RUN)(?:\s+--\w+=\S+)+", r"\1", text, flags=re.M | re.I))
                yield from ((p, *f) for f in dict.fromkeys(repo.seen))
            except Exception:
                yield p, "", "", "?", ""


def pins(files):
    """Files next to the setting that name a Node or npm version with an old npm."""
    repo = C.Repo(files)
    for d in repo.dirs:
        for n in (".nvmrc", ".node-version", ".tool-versions", "mise.toml", ".mise.toml", "package.json"):
            p = repo.path(d, n)
            if files.get(p):
                try:
                    found, _ = C.Repo({p: files[p], **{q: t for q, t in files.items() if q.endswith(".npmrc")}}).fallback()
                except Exception:
                    continue
                if "ign" in found:
                    yield p


def stops(files, rc):
    """engines at the top, and engine-strict in every .npmrc with the setting: an old npm should stop instead of ignoring it."""
    wants = str(C.dct(C.load_json(files.get("package.json") or "{}").get("engines")).get("npm") or "")
    old = [v for v in ((a, b, c) for a in range(6, 12) for b in range(31) for c in range(10)) if v < C.KEEPS]
    strict = [(re.findall(r"^engine-strict\s*=\s*(\S*)", files[p], re.M) or [""])[-1] == "true" for p in rc]
    return bool(wants) and C.satisfying(wants, old) == set() and bool(strict) and all(strict)


def others(files, rc):
    """pnpm, Yarn and Bun next to the setting."""
    top = {os.path.dirname(p) for p in rc} | {""}
    base = lambda p: p.rsplit("/", 1)[-1]  # noqa: E731
    pm = re.match(r"(pnpm|yarn|bun)@(\d+)\.(\d+)", str(C.load_json(files.get("package.json") or "{}").get("packageManager") or ""))
    tools = {LOCKS[base(p)] for p in files if base(p) in LOCKS and os.path.dirname(p) in top} | ({{"pnpm": "pnpm", "yarn": "Yarn", "bun": "Bun"}[pm[1]]} if pm else set())
    for tool in sorted(tools - {"npm"}):
        name, key = OWN[tool]
        values = [m[1] for p, t in files.items() if base(p) == name for m in re.finditer(rf"^\s*{key}\s*[:=]\s*[\"']?(\w+)", t or "", re.M)]
        if not any(v.strip("0") for v in values):
            yield f"LOOK {tool} does not read npm's line. It needs {key} in {name}, and I found none that is switched on."
        elif tool == "pnpm" and pm and pm[1] == "pnpm" and (int(pm[2]), int(pm[3])) < (10, 16):
            yield f"LOOK packageManager names pnpm {pm[2]}.{pm[3]}. Before 10.16 pnpm ignores its own {key} too."


def report(files):
    rc = sorted(p for p, t in files.items() if p.rsplit("/", 1)[-1] == ".npmrc" and C.age_line(t or "") == "active")
    env = sorted(p for p, t in files.items() if p.startswith(".github/") and re.search(r"\bNPM_CONFIG_MIN_RELEASE_AGE[\"']?\s*:", t or "", re.I))
    if not rc and not env:
        return ["No min-release-age in a .npmrc or a workflow here. I do not check your home folder."], 0
    where = rc + env
    out = ["min-release-age is set in " + ", ".join(where[:6]) + (f" and {len(where) - 6} more files" if len(where) > 6 else ""), *others(files, rc)]
    rows, guarded = list(installs(files)), stops(files, rc)
    if guarded:
        out.append("note engines and engine-strict are set: an old npm should stop where it reads them. So the lines below are notes.")
    locked = any(LOCKS.get(p.rsplit("/", 1)[-1]) == "npm" for p in files)
    for kind in ("named", "update", "install", "node", "ci"):
        groups = {}
        for place, job, command, k, v in rows:
            if k == kind and v == "ign":
                groups.setdefault(command, []).append(f"{place} ({job})")
        for command, places in groups.items():
            off = kind not in ("ci", "node") and (not guarded or re.search(r"--engine-strict=false|--no-engine-strict", command))
            out += [f"{'OFF ' if off else 'note'} {f'`{command}`' if command else 'A job'} with an npm older than 11.10: {SAY['no lockfile' if kind == 'install' and not locked else kind]}.", *("       " + x for x in dict.fromkeys(places))]
    out += [f"{'note' if guarded else 'OFF '} {p} names a version with an npm older than 11.10. Whoever updates the lockfile with it has no protection." for p in dict.fromkeys(pins(files))]
    unclear = sorted({r[0] for r in rows if r[3] == "?" or not isinstance(r[4], str)})
    if unclear:
        out += ["?    I cannot tell the npm in all of these:", *("       " + x for x in unclear)]
    if len(out) == 1:
        out.append("I found no old npm in your workflows, Dockerfiles and version files.")
    found = any(x.startswith(("OFF", "LOOK")) for x in out)
    return out + ["", LIMITS] + (["How to repair it: https://balistid.github.io/min-release-age/"] if found else []), int(found)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if not os.path.isdir(sys.argv[1]):
        sys.exit(f"{sys.argv[1]} is not a folder")
    C.load_yaml, C.INSTALL = with_names, set(C.INSTALL) | UPDATE
    lines, code = report(read(sys.argv[1]))
    print("\n".join(re.sub(r"[^\n\x20-\x7e\xa0-\ud7ff\ue000-\uffff]", "?", x) for x in lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
