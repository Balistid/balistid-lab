# Existing tool: none found (searched GitHub and the web for a count of projects whose npm ignores min-release-age, 2026-12-23)
"""Classifies the fetched repositories and writes data/results.jsonl, data/tables.md and data/examples-v2.md. Reads data/repos.jsonl once."""
import collections, functools, hashlib, json, math, os, random, sys, time  # noqa: E401
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(HERE)
import classify as C  # noqa: E402
D = os.path.join(HERE, "data")
CLASSES = ["IGNORES", "SOME", "APPLIES", "UNKNOWN", "NOT NPM"]
DECIDED = ["IGNORES", "SOME", "APPLIES"]


def wilson(k, n, z=1.959964):
    if not n:
        return "-"
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return f"{100 * (mid - half):.1f}-{100 * (mid + half):.1f}"


def share(k, n):
    return f"{k} / {n} = {100 * k / n:.1f} % [{wilson(k, n)}]" if n else "0 / 0"


def rank(seed, name):
    return hashlib.sha256(f"{seed}:{name.lower()}".encode()).hexdigest()


def state(r):
    """'active', or why the repository is not counted."""
    if r.get("gone") or r.get("private") or not r.get("head"):
        return "gone, private or empty"
    lines = [C.age_line(r["files"][p]) for p in r["hit_paths"] if r["files"].get(p) is not None]
    if not lines:
        return "file not readable on the default branch today"
    for kind in ("active", "zero", "not-a-number", "commented", "pnpm-key"):
        if kind in lines:
            return kind
    return "no such line today"


def one_per_owner(rows):
    best = {}
    for x in rows:
        o = x["repo"].split("/")[0].lower()
        if o not in best or rank(20261223, x["repo"]) < rank(20261223, best[o]["repo"]):
            best[o] = x
    return sorted(best.values(), key=lambda x: x["repo"])


def main_numbers(rows):
    c = collections.Counter(x["class"] for x in rows)
    bad, dec = c["IGNORES"] + c["SOME"], sum(c[k] for k in DECIDED)
    return bad, dec


def table(rows, owners):
    a, b = collections.Counter(x["class"] for x in rows), collections.Counter(x["class"] for x in owners)
    t = ["| class | one per owner: n, share, 95 % | all: n, share, 95 % |", "|---|---|---|"]
    t += [f"| {k} | {share(b[k], len(owners))} | {share(a[k], len(rows))} |" for k in CLASSES]
    return "\n".join(t)


def classify_one(r, anyinstall=False, drop_external=False, latest_old=False):
    C.ANY_INSTALL, C.DROP_EXTERNAL = anyinstall, drop_external
    saved = dict(C.RUNNERS)
    if latest_old:
        C.RUNNERS.update({"ubuntu-latest": False})
    res = C.classify(r["files"], r["repo"])
    C.RUNNERS.update(saved)
    C.ANY_INSTALL = C.DROP_EXTERNAL = False
    res.update({k: r[k] for k in ("repo", "fork", "archived", "template", "stars", "owner_type")})
    return res


def old_npm_pins(r):
    if not any("ockerfile" in p and t for p, t in r["files"].items()) and not any(os.path.basename(p) in (".nvmrc", ".node-version", ".tool-versions", "package.json", "mise.toml", ".mise.toml") and t for p, t in r["files"].items()):
        return False
    repo = C.Repo(r["files"])
    repo.name = None
    return "ign" in repo.fallback()[0]


def stream():
    """Reads data/repos.jsonl once and keeps only results, not files."""
    plain_yaml = C.load_yaml
    cached = functools.lru_cache(maxsize=None)(plain_yaml)
    C.load_yaml = cached
    states, rows, variants, digests, old_pins = collections.Counter(), [], {k: [] for k in VARIANTS}, {}, {}
    with open(f"{D}/repos.jsonl") as f:
        for n, line in enumerate(f, 1):
            r = json.loads(line)
            st = state(r)
            states[st] += 1
            if st == "active":
                rows.append(classify_one(r))
                for k, kw in VARIANTS.items():
                    variants[k].append(classify_one(r, **kw))
                digests[r["repo"]] = digest(r)
                old_pins[r["repo"]] = rows[-1]["class"] == "APPLIES" and old_npm_pins(r)
                cached.cache_clear()
            if n % 500 == 0:
                print(time.strftime("%T"), n, flush=True, file=sys.stderr)
    C.load_yaml = plain_yaml
    for x in (rows, *variants.values()):
        x.sort(key=lambda y: y["repo"])
    return states, rows, variants, digests, old_pins


VARIANTS = {"anyinstall": {"anyinstall": True}, "runner": {"latest_old": True}, "external": {"drop_external": True}}


def main():
    states, rows, variants, digests, old_pins = stream()
    owners = one_per_owner(rows)
    with open(f"{D}/results.jsonl", "w") as f:
        f.writelines(json.dumps(x) + "\n" for x in rows)
    md = [f"repositories fetched {sum(states.values())}; counted {len(rows)}; owners {len(owners)}; forks {sum(x['fork'] for x in rows)}, archived {sum(x['archived'] for x in rows)}, "
          f"templates {sum(x['template'] for x in rows)}, repositories beyond the first of an owner {len(rows) - len(owners)}",
          "not counted: " + ", ".join(f"{k} {v}" for k, v in states.most_common() if k != "active"), "", table(rows, owners), ""]

    md.append("## Main number: IGNORES or SOME among npm repositories that can be decided")
    subsets = [("all decided", lambda x: True), ("decided from workflows", lambda x: x["source"] == "workflow"), ("decided from the fallback", lambda x: x["source"] == "fallback"),
               ("without forks, archived, templates", lambda x: not (x["fork"] or x["archived"] or x["template"])), (".npmrc at the root", lambda x: not x["nested"]),
               ("setting only in a subdirectory", lambda x: x["nested"]), ("10 stars or more", lambda x: x["stars"] >= 10), ("owner is an organisation", lambda x: x["owner_type"] == "Organization")]
    md += ["| subset | one per owner | all |", "|---|---|---|"]
    for label, f in subsets:
        md.append(f"| {label} | {share(*main_numbers([x for x in owners if f(x)]))} | {share(*main_numbers([x for x in rows if f(x)]))} |")
    for label, pick in (("IGNORES only, among decided", ["IGNORES"]), ("SOME only, among decided", ["SOME"])):
        md.append("| " + label + " | " + " | ".join(share(sum(x["class"] in pick for x in s), main_numbers(s)[1]) for s in (owners, rows)) + " |")
    md.append("| bounds if every UNKNOWN npm repository went one way | " + " | ".join(
        f"{100 * (bad + known) / n:.1f} to {100 * (bad + unknown) / n:.1f} %" for bad, known, unknown, n in (
            (main_numbers(s)[0], sum(x["class"] == "UNKNOWN" and x["known_ignoring"] for x in s), sum(x["class"] == "UNKNOWN" for x in s), sum(x["class"] != "NOT NPM" for x in s))
            for s in (owners, rows))) + " |")

    for label, k in (("if `ubuntu-latest` still carried npm 10", "runner"), ("if external reusable workflows and actions that install were left out", "external"),
                     ("older rule: every non-global install counts, also `npm install x` and installs outside the checkout", "anyinstall")):
        md.append(f"| {label} | {share(*main_numbers(one_per_owner(variants[k])))} | {share(*main_numbers(variants[k]))} |")

    md += ["", "## NOT NPM by tool (one per owner / all)"]
    a, b = (collections.Counter(x["tool"] for x in s if x["class"] == "NOT NPM") for s in (owners, rows))
    md += [f"- {k}: {a[k]} / {v}" for k, v in b.most_common()]
    md += ["", "## `npm ci` only (every npm install job found in workflows is npm ci)"]
    for k in DECIDED + ["UNKNOWN"]:
        for label, s in (("one per owner", owners), ("all", rows)):
            sel = [x for x in s if x["class"] == k and x["source"] == "workflow"]
            md.append(f"- {k}, {label}: {share(sum(x['ci_only'] for x in sel), len(sel))}")
    md += ["", "## UNKNOWN reasons (one per owner / all)"]
    a, b = (collections.Counter(x["reason"] for x in s if x["class"] == "UNKNOWN") for s in (owners, rows))
    md += [f"- {k}: {a[k]} / {v}" for k, v in b.most_common()]

    applies = [x for x in rows if x["class"] == "APPLIES" and x["source"] == "workflow"]
    old = sum(old_pins[x["repo"]] for x in applies)
    md += ["", f"APPLIES from workflows whose version pins or Dockerfile point to an old npm: {share(old, len(applies))}"]
    if os.path.exists(f"{D}/results-v1.jsonl"):
        before = {x["repo"]: x["class"] for x in map(json.loads, open(f"{D}/results-v1.jsonl"))}
        md += ["", "## Class changes against the version before the second reader (one per owner / all)", "| from | to | one per owner | all |", "|---|---|---|---|"]
        a, b = (collections.Counter((before[x["repo"]], x["class"]) for x in s if before[x["repo"]] != x["class"]) for s in (owners, rows))
        md += [f"| {p} | {q} | {a[p, q]} | {v} |" for (p, q), v in b.most_common()]
    open(f"{D}/tables.md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))

    pick = random.Random(1010)
    with open(f"{D}/examples-v2.md", "w") as f:
        for k in CLASSES:
            pool = [x for x in rows if x["class"] == k]
            for x in pick.sample(pool, min(10, len(pool))):
                f.write(f"## {k} {x['repo']} source={x['source']} reason={x['reason']} tool={x['tool']} ci_only={x['ci_only']}\n{digests[x['repo']]}\n")


def digest(r):
    """The lines of a repository that a person needs to check the class by hand."""
    import re
    want = re.compile(r"npm(?!js)|pnpm|yarn|\bbun\b|node|runs-on|uses:|container|corepack|nvm|volta|packageManager|^\s*FROM|matrix|release-age", re.I)
    out = ["files: " + " ".join(p for p, t in sorted(r["files"].items()) if "/" not in p or "workflows" in p)]
    for p, t in sorted(r["files"].items()):
        if t is None:
            continue
        lines = [l.strip() for l in t.splitlines() if want.search(l) and not re.search(r'^\s*"[@\w./-]+":\s*"[~^]?\d', l)]
        if lines:
            out.append(f"  [{p}] " + " ¦ ".join(l[:90] for l in lines[:25]))
    return "\n".join(out)


if __name__ == "__main__":
    main()
