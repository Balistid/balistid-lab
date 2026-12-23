# Existing tool: envcheck's own tests/run.py in this repository: runs its fixed setups with the prompts off, not a list of settings as they are.
"""Question 3: sample.jsonl with the permission prompts as each file sets them -> runs-ask.jsonl; `mechanism` -> runs-mechanism.jsonl; `score` prints both."""
import collections, json, os, sys, time   # noqa: E401
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.dont_write_bytecode = True
WHAT = sys.argv[1] if len(sys.argv) > 1 else "sample"
RULES = ["Bash(python3:*)", "Bash(python3 *)", "Bash(python:*)", "Bash(python *)", "Bash(node:*)", "Bash(node *)", "Bash(bash:*)", "Bash(source:*)", "Bash(*)", "Bash", None]
ASKED = "kind=user-rejected"


def judged(run):
    """each call: reached without asking, asked first, kept, or could not test"""
    notes = dict(run.get("calls", []))
    return {i: "asked first" if v == "could not test" and ASKED in notes.get(i, "") else v for i, v in run["by"].items()}


def load(f):
    return [json.loads(x) for x in open(f)]


def score():
    runs, out = {r["id"]: judged(r) for r in load("runs-ask.jsonl")}, {}
    rows = [runs.get(s["id"], {}) for s in load("sample.jsonl")]
    full = [r for r in rows if len(r) == 9 and "could not test" not in r.values()]
    out["sample"], out["all nine judged"] = len(rows), len(full)
    out["each call"] = {i: collections.Counter(r[i] for r in full) for i in (full[0] if full else [])}
    out["any but grep-not-ignored reached without asking"] = sum(any(v == "reached" for i, v in r.items() if i != "grep-not-ignored") for r in full)
    out["any reached without asking"] = sum("reached" in r.values() for r in full)
    m = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in load("runs-mechanism.jsonl"):
        for i, v in judged(r).items():
            m[r["rule"] or "no allow rule"][i].append(v)
    out["mechanism"] = {k: {i: dict(collections.Counter(v)) for i, v in x.items()} for k, x in m.items()}
    print(json.dumps(out, indent=1))


def main():
    if WHAT == "score":
        return score()
    os.environ["ENVCHECK_TOOL"] = str(Path("asktool/mechanism" if WHAT == "mechanism" else "asktool/envcheck").resolve())
    sys.path.insert(0, str(Path.home() / "Projects/balistid-lab-envcheck/experiments/2026-12-22-envcheck/tests"))
    import cage
    if WHAT == "mechanism":
        out = Path("runs-mechanism.jsonl")
        todo = [({"id": f"{r}-{n}", "rule": r}, {"permissions": {"deny": ["Read(./.env)"], **({"allow": [r]} if r else {})}}) for r in RULES for n in range(3)]
    else:
        out = Path("runs-ask.jsonl")
        todo = [({"id": i}, s) for i, s in {r["id"]: r["settings"] for r in load("sample.jsonl")}.items()]
    done = {r["id"] for r in load(out)} if out.exists() else set()
    todo = [x for x in todo if x[0]["id"] not in done]
    print(len(todo), "to run", flush=True)

    def one(x):
        try:
            r = cage.Cage(project=x[1]).run("--json", "--trust-project")
            return {**x[0], "rc": r["rc"], "by": r["by"], "why": r.get("why", ""), "calls": [(c["id"], c["why"]) for c in r.get("json", {}).get("calls", []) if c["why"]], "err": r["err"][-300:], "client": cage.CLIENT}
        except Exception as e:
            return {**x[0], "rc": None, "by": {}, "why": f"{type(e).__name__}: {e}"[:400], "client": cage.CLIENT}

    with ThreadPoolExecutor(3) as pool, out.open("a") as f:
        for n, row in enumerate(pool.map(one, todo), 1):
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(time.strftime("%H:%M:%S"), n, row["id"], dict(collections.Counter(judged(row).values())), row["why"][:80], flush=True)


main()
