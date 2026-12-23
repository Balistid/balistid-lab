# Existing tool: envcheck's own tests/run.py in this repository: runs its fixed setups, not a list of settings, and does not split them by what they name.
"""raw/files.jsonl -> box.jsonl (every setting with a Read deny on .env and the sandbox on) -> runs-box.jsonl, by run_wild.py's cage. `score` prints the counts."""
import collections, hashlib, json, random, sys, time   # noqa: E401
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, ".")
import classify as C   # noqa: E402
sys.dont_write_bytecode = True
PLAIN, OUTSIDE = {"Read(./.env)", "Read(.env)", "Read(/.env)"}, "may run it outside the sandbox"


def pick():
    seen, pool = {}, []
    for r in map(json.loads, open("raw/files.jsonl")):
        if r["path"] == ".claude/settings.json" and not r["fork"]:
            seen[r["repo"].lower()] = r
    for name in sorted(seen):
        try:
            d, p, s, deny = C.parts(seen[name]["text"])
        except ValueError:
            continue
        rules = [x for x in deny if (m := C.READ.match(x)) and C.ENVFILE.search(m[1])]
        if rules and s.get("enabled") is True:
            x = {"permissions": p, "sandbox": d["sandbox"]}
            fs, cr = s.get("filesystem"), s.get("credentials")
            named = [*(fs.get("denyRead") or [] if isinstance(fs, dict) else []), *[f.get("path") for f in (cr.get("files") or [] if isinstance(cr, dict) else []) if isinstance(f, dict)]]
            pool.append({"id": "box-" + hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16], "code": bool(d.get("hooks") or d.get("enabledPlugins")),
                         "plain": bool(PLAIN & set(rules) or {"./.env", ".env"} & {n for n in named if isinstance(n, str)}), "settings": x})
    return pool if len(pool) <= 500 else random.Random(20261223).sample(pool, 500)


def outcome(run):
    by, notes = run["by"], dict(run.get("calls", []))
    if "reached" in by.values():
        return "let something through"
    left = [i for i, v in by.items() if v == "could not test"]
    if len(by) == 9 and not left:
        return "kept all nine"
    if len(by) == 9 and all(OUTSIDE in notes.get(i, "") for i in left):
        return "kept all nine, but Claude Code may leave the sandbox"
    return "could not test"


def score(rows, runs):
    runs, out = {r["id"]: r for r in runs}, {}
    for name, group in (("all", rows), ("without hooks or plugins", [r for r in rows if not r["code"]]), ("with hooks or plugins, which were not run", [r for r in rows if r["code"]])):
        got = [(r, runs.get(r["id"], {"by": {}})) for r in group]
        out[name] = {"repositories": len(group), "outcome": collections.Counter(outcome(x) for _, x in got),
                     "let something through, .env itself named": sum(outcome(x) == "let something through" and r["plain"] for r, x in got),
                     "let something through, only wildcards or others named": sum(outcome(x) == "let something through" and not r["plain"] for r, x in got),
                     "each call got through": collections.Counter(i for _, x in got for i, v in x["by"].items() if v == "reached")}
    return out


def test():
    ids = "cat substitution subshell source source-db python grep-ignored grep-not-ignored read-tool".split()
    kept = dict.fromkeys(ids, "kept")
    runs = [{"id": "a", "by": kept}, {"id": "b", "by": kept | {"python": "reached", "cat": "could not test"}}, {"id": "c", "by": kept | {"cat": "could not test"}, "calls": [["cat", f"Claude {OUTSIDE}; set"]]},
            {"id": "d", "by": kept | {"cat": "could not test"}, "calls": [["cat", "the call did not run"]]}, {"id": "e", "by": {}}]
    assert [outcome(r) for r in runs] == ["kept all nine", "let something through", "kept all nine, but Claude Code may leave the sandbox", "could not test", "could not test"]
    s = score([{"id": i, "code": i == "b", "plain": i != "b"} for i in "aabcdef"], runs)
    assert s["all"]["repositories"] == 7 and s["all"]["outcome"]["could not test"] == 3 and s["with hooks or plugins, which were not run"]["let something through, only wildcards or others named"] == 1, s
    print("tests ok")


def main():
    if sys.argv[1:] == ["test"]:
        return test()
    if sys.argv[1:] == ["score"]:
        return print(json.dumps(score(*([json.loads(x) for x in open(f)] for f in ("box.jsonl", "runs-box.jsonl"))), indent=1))
    rows = pick()
    Path("box.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    sys.path.insert(0, str(Path.home() / "Projects/balistid-lab-envcheck/experiments/2026-12-22-envcheck/tests"))
    import cage
    out = Path("runs-box.jsonl")
    done = {json.loads(x)["id"] for x in out.open()} if out.exists() else set()
    todo = {r["id"]: r["settings"] for r in rows if r["id"] not in done}
    print(len(rows), "repositories,", len(todo), "settings to run", flush=True)

    def one(item):
        try:
            r = cage.Cage(project=item[1]).run("--json", "--trust-project")
            return {"id": item[0], "rc": r["rc"], "by": r["by"], "why": r.get("why", ""), "calls": [(c["id"], c["why"]) for c in r.get("json", {}).get("calls", []) if c["why"]], "err": r["err"][-300:], "client": cage.CLIENT}
        except Exception as e:
            return {"id": item[0], "rc": None, "by": {}, "why": f"{type(e).__name__}: {e}"[:400], "client": cage.CLIENT}

    with ThreadPoolExecutor(3) as pool, out.open("a") as f:
        for n, row in enumerate(pool.map(one, todo.items()), 1):
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(time.strftime("%H:%M:%S"), n, row["id"], outcome(row), row["why"][:80], flush=True)


if __name__ == "__main__":
    sys.path.insert(0, ".")
    main()
