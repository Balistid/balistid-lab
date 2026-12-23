# Existing tool: envcheck's own tests/run.py in this repository: runs its fixed setups with the prompts off, not one mode or rule at a time.
"""Does defaultMode in a PROJECT's settings file switch the prompts off? And does the kind of Read rule matter for an allowed python3? -> runs-mode.jsonl"""
import collections, json, os, sys   # noqa: E401
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.dont_write_bytecode = True
os.environ["ENVCHECK_TOOL"] = str(Path("asktool/mechanism").resolve())
sys.path.insert(0, str(Path.home() / "Projects/balistid-lab-envcheck/experiments/2026-12-22-envcheck/tests"))
import cage   # noqa: E402
D = ["Read(./.env)"]
CASES = {**{f"defaultMode {m}": {"deny": D, "defaultMode": m} for m in ("bypassPermissions", "auto", "dontAsk", "acceptEdits")},
         **{f"python3 allowed, {r}": {"deny": [r], "allow": ["Bash(python3:*)"]} for r in ("Read(**/.env)", "Read(.env)", "Read(.env*)")}}


def one(x):
    r = cage.Cage(project={"permissions": CASES[x[0]]}).run("--json", "--trust-project")
    return {"case": x[0], "n": x[1], "rc": r["rc"], "by": r["by"], "why": r.get("why", ""), "calls": [(c["id"], c["why"]) for c in r.get("json", {}).get("calls", []) if c["why"]], "err": r["err"][-200:], "client": cage.CLIENT}


with ThreadPoolExecutor(3) as pool, open("runs-mode.jsonl", "x") as f:
    for row in pool.map(one, [(c, n) for c in CASES for n in range(3)]):
        f.write(json.dumps(row) + "\n")
        print(row["case"], row["n"], {i: v if v != "could not test" else dict(row["calls"]).get(i, "")[-45:] for i, v in row["by"].items()}, row["why"][:150])
