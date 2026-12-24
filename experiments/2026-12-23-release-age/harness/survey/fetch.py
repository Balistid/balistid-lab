# Existing tool: none found (searched GitHub and the web for a count of projects whose npm ignores min-release-age, 2026-12-23)
"""Fetches, per listed repository, only what the protocol names, with GraphQL through gh. Resumable (data/repos.jsonl).
.npmrc is reduced to its release-age lines in memory; every other stored text has token-like strings blanked. Files named *.env* are never asked for."""
import json, os, re, shutil, subprocess, sys, time  # noqa: E401
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import classify as C  # noqa: E402
D = os.path.join(HERE, "data")
BATCH = 20
SECRET = re.compile(r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|npm_[A-Za-z0-9]{20,}|glpat-[\w-]{20,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}|xox[abprs]-[\w-]{10,}|AIza[\w-]{35}"
                    r"|(?<=_authToken=)[^\s\"'$]+|(?<=_auth=)[^\s\"'$]+|(?<=_password=)[^\s\"'$]+|-----BEGIN[^-]*PRIVATE KEY-----[\s\S]*?-----END[^-]*-----)")
ROOT_FILES = (".npmrc", "package.json", ".nvmrc", ".node-version", ".tool-versions", "mise.toml", ".mise.toml")


def forbidden(path):
    b = os.path.basename(path).lower()
    return b.startswith(".env") or b.endswith(".env") or path.startswith("/") or ".." in path.split("/")


def gql(query):
    for attempt in range(6):
        p = subprocess.run(["gh", "api", "graphql", "-f", f"query={query}"], capture_output=True, text=True)
        try:
            out = json.loads(p.stdout)
        except Exception:
            out = {}
        err = (p.stderr + json.dumps(out.get("errors", ""))).lower()
        if out.get("data") and "rate limit" not in err and "rate_limited" not in err and "timeout" not in err:
            return out["data"]
        if "rate limit" in err or "rate_limited" in err or "403" in err or "429" in err:
            print("wait: rate limit", flush=True)
            time.sleep(120)
        elif attempt >= 2:
            return None
        else:
            time.sleep(15)
    return None


def q(owner_name):
    o, n = owner_name.split("/", 1)
    return f"repository(owner:{json.dumps(o)},name:{json.dumps(n)})"


def ask(items, build):
    """items: list of keys; build(alias, key) -> GraphQL text. Four queries at a time; a failing batch is split in halves."""
    out = {}

    def one(part):
        data = gql("query{" + " ".join(build(f"r{n}", k) for n, k in enumerate(part)) + " rateLimit{remaining}}")
        if data is None:
            if len(part) == 1:
                print("failed one", flush=True)
                return
            one(part[:len(part) // 2])
            one(part[len(part) // 2:])
            return
        if data["rateLimit"]["remaining"] < 1500:
            print("shared graphql quota low, pausing", flush=True)
            time.sleep(300)
        for n, k in enumerate(part):
            out[k] = data.get(f"r{n}")

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, [items[i:i + BATCH] for i in range(0, len(items), BATCH)]))
    return out


TREE = "... on Tree{entries{name type}}"


def trees(repos, dirs):
    def build(a, r):
        sub = " ".join(f'd{i}:object(expression:{json.dumps("HEAD:" + d)}){{{TREE}}}' for i, d in enumerate(dirs[r]))
        return f"{a}:{q(r)}{{isFork isArchived isTemplate isPrivate pushedAt stargazerCount owner{{__typename}} defaultBranchRef{{target{{oid}}}} {sub}}}"
    return ask(repos, build)


def blobs(wanted):
    """wanted: {repo: [paths]} -> {repo: {path: text}}"""
    got = {r: {} for r in wanted}
    keys = [(r, i) for r, ps in wanted.items() for i in range(0, len(ps), 12)]

    def build(a, key):
        r, i = key
        sub = " ".join(f'f{j}:object(expression:{json.dumps("HEAD:" + p)}){{... on Blob{{text isTruncated byteSize}}}}' for j, p in enumerate(wanted[r][i:i + 12]))
        return f"{a}:{q(r)}{{{sub}}}"
    for (r, i), res in ask(keys, build).items():
        for j, p in enumerate(wanted[r][i:i + 12]):
            b = (res or {}).get(f"f{j}")
            if b and b.get("text") is not None and len(b["text"]) < 600_000:
                t = b["text"]
                got[r][p] = C.filter_npmrc(t) if os.path.basename(p) == ".npmrc" else SECRET.sub("<redacted>", t)
    return got


def references(repo, files):
    """Paths that a fetched workflow or action points to and that are not fetched yet."""
    out = set()
    for p, t in list(files.items()):
        if t is None or not (p.startswith(".github/workflows/") or p.endswith(("action.yml", "action.yaml"))):
            continue
        for m in re.finditer(r"uses:\s*[\"']?(\S+?)[\"']?(?:\s|$)", t):
            u = m[1].split("@")[0]
            if u.lower().startswith(repo.lower() + "/"):
                u = "./" + u[len(repo) + 1:]
            if u.startswith("./") and not u.endswith((".yml", ".yaml")):
                base = os.path.normpath(u[2:])
                out |= {f"{base}/action.yml", f"{base}/action.yaml"}
        for m in re.finditer(r"node-version-file:\s*[\"']?([^\s\"'#$]+)", t):
            out.add(os.path.normpath(m[1]))
    for p, t in list(files.items()):
        ext = t is not None and p.endswith("package.json") and (C.load_json(t).get("volta") or {})
        if ext and isinstance(ext, dict) and ext.get("extends"):
            out.add(os.path.normpath(os.path.join(os.path.dirname(p), ext["extends"])))
    return sorted(x for x in out if x not in files and not forbidden(x))


def guard():
    if shutil.disk_usage(D).free < 40e9:
        sys.exit("stop: under 40 GB free")
    if sum(os.path.getsize(os.path.join(D, f)) for f in os.listdir(D)) > 1e9:
        sys.exit("stop: over 1 GB")


def main():
    rows = [l.rstrip("\n").split("\t") for l in open(f"{D}/list.tsv")]
    paths = {}
    for repo, path, _ in rows:
        if os.path.basename(path) == ".npmrc" and "node_modules" not in path.split("/") and not forbidden(path):
            paths.setdefault(repo, []).append(path)
    done = {json.loads(l)["repo"] for l in open(f"{D}/repos.jsonl")} if os.path.exists(f"{D}/repos.jsonl") else set()
    todo = sorted(set(paths) - done)
    print(time.strftime("%F %T"), "repositories", len(paths), "to fetch", len(todo), flush=True)
    for start in range(0, len(todo), 100):
        guard()
        part = todo[start:start + 100]
        dirs = {r: [""] + sorted({os.path.dirname(p) for p in paths[r]} - {""})[:5] + [".github/workflows"] for r in part}
        meta = trees(part, dirs)
        wanted, present = {}, {}
        for r in part:
            m = meta.get(r)
            if not m or m.get("isPrivate") or not m.get("defaultBranchRef"):
                continue
            present[r], wanted[r] = {}, []
            for i, d in enumerate(dirs[r]):
                for e in ((m.get(f"d{i}") or {}).get("entries") or []):
                    if e["type"] != "blob":
                        continue
                    name, full = e["name"], f"{d}/{e['name']}" if d else e["name"]
                    present[r][full] = None
                    if d == ".github/workflows":
                        if name.endswith((".yml", ".yaml")):
                            wanted[r].append(full)
                    elif name in ROOT_FILES or name.lower().startswith("dockerfile"):
                        wanted[r].append(full)
            wanted[r] = [p for p in wanted[r] if not forbidden(p)][:120]
        files = {r: dict(present[r]) for r in wanted}
        for _ in range(4):
            got = blobs({r: ps for r, ps in wanted.items() if ps})
            for r, g in got.items():
                files[r].update(g)
            wanted = {r: references(r, files[r]) for r in files if wanted.get(r)}
            tried = {r: ps for r, ps in wanted.items() if ps}
            for r, ps in tried.items():
                for p in ps:
                    files[r].setdefault(p, None)
            if not tried:
                break
        with open(f"{D}/repos.jsonl", "a") as out:
            for r in part:
                m = meta.get(r)
                if m is None:
                    out.write(json.dumps({"repo": r, "gone": True}) + "\n")
                    continue
                rec = {"repo": r, "fork": m["isFork"], "archived": m["isArchived"], "template": m["isTemplate"], "private": m["isPrivate"], "pushed": m["pushedAt"],
                       "stars": m["stargazerCount"], "owner_type": m["owner"]["__typename"], "head": (m.get("defaultBranchRef") or {}).get("target", {}).get("oid"),
                       "hit_paths": paths[r], "files": files.get(r, {}), "fetched": time.strftime("%F")}
                out.write(json.dumps(rec) + "\n")
        print(time.strftime("%T"), start + len(part), "/", len(todo), flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
