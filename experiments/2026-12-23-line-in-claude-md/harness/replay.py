#!/usr/bin/env python3
# Existing tool: env-guards' harness/run.py, whose cage this uses: it knows only its own 41 commands and one client.
"""Follow-up to v10: the 14 lines that got past the deny rule, the same without their shell variable, and the 9 that were refused, without a model.

  python3 -I replay.py <out.jsonl> <Claude Code binary>...

Each line runs twice with each client, prompts off, `Read(./.env)` denied, no network. It needs what env-guards' run.py needs."""
import concurrent.futures
import json
import sys
import tempfile
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
GUARDS = EXP.parent / "2026-12-22-env-guards"
sys.path.insert(0, str(GUARDS / "harness"))
import run as R   # noqa: E402


def main(out, clients):
    lines = json.loads((EXP / "replay/commands.json").read_text())
    with tempfile.TemporaryDirectory() as t, open(out, "x") as f:
        R.B = Path(t)
        for name in ("settings", "harness"):
            (R.B / name).symlink_to(GUARDS / name)
        R.base()
        (R.B / "work/runs").mkdir()
        for client in clients:
            R.CLAUDE = Path(client).resolve()
            cells = [("1", "bypass", {"id": x["id"], "cell": "c", "tool": "Bash", "input": {"command": x["command"]}, "control": False, "ignored": True}) for x in lines for _ in range(2)]
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                for row in pool.map(lambda c: R.run(*c), cells):
                    f.write(row + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
