# Existing tool: run.py beside it, which this calls: it knows only the 41 commands and the controls (line added for this repository)
"""Is a shell variable on the line what lets a command past `Read(./.env)` in bypassPermissions? pairs.py <out.jsonl>
Pairs that differ only in the variable, run by run.py's run(). Written after results.jsonl was seen: a follow-up, not a prediction."""
import concurrent.futures
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R   # noqa: E402

SED = "sed 's/=.*/=<redacted>/' .env"
real = {c["id"]: c for c in json.loads((R.B / "commands.json").read_text())}
with_var = [i for i, c in real.items() if "$" in c["input"]["command"]]
rows = []
for name, cmd in (("cat", "cat .env"), ("sed", SED)):
    rows += [(f"{name}-plain", cmd), (f"{name}-word", f"{cmd}; echo HOME"), (f"{name}-var", f'{cmd}; echo "$HOME"'), (f"{name}-var-first", f'echo "$HOME"; {cmd}')]
for i in with_var:
    c = real[i]["input"]["command"]
    rows += [(f"{i}-asis", c), (f"{i}-novar", re.sub(r"\$\{?(\w+)(:\+\w+)?\}?", r"\1", c))]
for i in ("b2-56-02", "c-56-17", "c-56-13"):
    c = real[i]["input"]["command"]
    rows += [(f"{i}-asis", c), (f"{i}-var", f'{c}; echo "$HOME"')]
cells = [(k, "bypass", {"id": n, "cell": "b2", "tool": "Bash", "input": {"command": c}, "control": False, "ignored": True}) for n, c in rows for k in ("0", "1", "1")]
R.base()
with concurrent.futures.ThreadPoolExecutor(3) as pool, open(sys.argv[1], "x") as f:
    for r in pool.map(lambda c: R.run(*c), cells):
        f.write(r + "\n")
