# Existing tool: envcheck's own tests/run.py in this repository: runs its fixed setups, not a list of settings.
"""Runs every different setting of sample.jsonl through envcheck in the cage of envcheck's tests (no network, made-up home). Can be started again."""
import json, os, sys, time   # noqa: E401
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
T = Path.home() / "Projects/balistid-lab-envcheck/experiments/2026-12-22-envcheck/tests"
sys.dont_write_bytecode = True
sys.path.insert(0, str(T))
import cage   # noqa: E402
OUT = Path("runs.jsonl")
done = {json.loads(x)["id"] for x in OUT.open()} if OUT.exists() else set()
todo = {}
for r in map(json.loads, open(sys.argv[1] if len(sys.argv) > 1 else "sample.jsonl")):
    if r["id"] not in done:
        todo.setdefault(r["id"], r["settings"])


def one(item):
    i, s = item
    start = time.time()
    try:
        r = cage.Cage(project=s).run("--json")
        row = {"id": i, "rc": r["rc"], "by": r["by"], "why": r.get("why", ""), "calls": [(c["id"], c["why"]) for c in r.get("json", {}).get("calls", []) if c["why"]], "asked": r["asked"], "err": r["err"][-300:]}
    except Exception as e:
        row = {"id": i, "rc": None, "by": {}, "why": f"{type(e).__name__}: {e}"[:400]}
    return {**row, "seconds": round(time.time() - start, 1), "client": cage.CLIENT}


print(len(todo), "to run", flush=True)
with ThreadPoolExecutor(int(os.environ.get("WILD_JOBS", 3))) as pool, OUT.open("a") as f:
    for n, row in enumerate(pool.map(one, todo.items()), 1):
        f.write(json.dumps(row) + "\n")
        f.flush()
        print(time.strftime("%H:%M:%S"), n, row["id"], row["rc"], sum(v == "reached" for v in row["by"].values()), row["why"][:80], row["seconds"], flush=True)
