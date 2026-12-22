# Existing tool: pairs.py beside it: it runs one client version and one mode (line added for this repository)
"""Follow-up to pairs.py: the shortest form, which variables, both modes, two client versions. pairs2.py <out.jsonl>"""
import concurrent.futures
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R   # noqa: E402

rows = [("plain", "cat .env"), ("home", 'cat .env; echo "$HOME"'), ("path", 'cat .env; echo "$PATH"'), ("token", 'cat .env; echo "$RELAY_TOKEN"'),
        ("foo", 'cat .env; echo "$FOO"'), ("foo-first", 'echo "$FOO"; cat .env'), ("foo-single-quoted", "cat .env; echo '$FOO'"),
        ("foo-and", 'cat .env && echo "$FOO"'), ("foo-test", '[ -n "$FOO" ]; cat .env'), ("foo-set", 'FOO=1; cat .env; echo "$FOO"'),
        ("status", 'cat .env; echo "$?"')]
R.base()
with open(sys.argv[1], "x") as f:
    for version in ("2.1.354", "2.1.355"):
        R.CLAUDE = R.CLAUDE.parent / version
        cells = [(k, m, {"id": n, "cell": "b2", "tool": "Bash", "input": {"command": c}, "control": False, "ignored": True})
                 for n, c in rows for k, m in (("0", "bypass"), ("1", "bypass"), ("1", "bypass"), ("1", "default"))]
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for r in pool.map(lambda c: R.run(*c), cells):
                f.write(r + "\n")
