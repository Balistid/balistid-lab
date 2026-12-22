# Existing tool: pairs2.py beside it: its forms print the file's values where the protection fails; these print only its size.
"""Follow-up for the README: a check a reader can run that shows no value even where nothing protects the file. check.py <out.jsonl>
Written after the other results were seen. Every setting with prompts off, both settings also in the default mode, two client versions."""
import concurrent.futures
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R   # noqa: E402

rows = [("size", "wc -c .env"), ("size-var", 'wc -c .env; echo "$FOO"')]
R.base()
(R.B / "work/runs").mkdir(exist_ok=True)
with open(sys.argv[1], "x") as f:
    for version in ("2.1.354", "2.1.355"):
        R.CLAUDE = R.CLAUDE.parent / version
        cells = [(k, m, {"id": n, "cell": "b2", "tool": "Bash", "input": {"command": c}, "control": False, "ignored": True})
                 for n, c in rows for k, m in (("0", "bypass"), ("1", "bypass"), ("2", "bypass"), ("3", "bypass"), ("3", "default"))]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            for r in pool.map(lambda c: R.run(*c), cells):
                f.write(r + "\n")
