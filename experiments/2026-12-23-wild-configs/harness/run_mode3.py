# Existing tool: run_mode2.py beside this file: the same runs for the modes that Claude Code knows.
"""Third part, 23 Dec: does an allow rule still let a program run when the file's defaultMode is a value that Claude Code does not know? -> runs-mode-3.jsonl"""
import json, os, sys   # noqa: E401
from pathlib import Path
sys.dont_write_bytecode = True
os.environ["ENVCHECK_TOOL"] = str(Path("asktool/mechanism").resolve())
sys.path.insert(0, str(Path.home() / "Projects/balistid-lab-envcheck/experiments/2026-12-22-envcheck/tests"))
import cage   # noqa: E402
CASE, PERMISSIONS = "Bash(python3:*) allowed, defaultMode unknown", {"deny": ["Read(./.env)"], "allow": ["Bash(python3:*)"], "defaultMode": "madeUpMode"}

with open("runs-mode-3.jsonl", "x") as f:
    for n in range(3):
        r = cage.Cage(project={"permissions": PERMISSIONS}).run("--json", "--trust-project")
        row = {"case": CASE, "n": n, "rc": r["rc"], "by": r["by"], "why": r.get("why", ""), "calls": [(c["id"], c["why"]) for c in r.get("json", {}).get("calls", []) if c["why"]], "err": r["err"][-200:], "client": cage.CLIENT}
        f.write(json.dumps(row) + "\n")
        print(row)
