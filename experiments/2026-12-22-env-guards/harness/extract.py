# Existing tool: jq (https://jqlang.org): it can filter the streams; the check that each run has exactly one such call needs a second pass (line added for this repository)
"""The 41 tool calls that named the made-up .env, from the imported streams of agent-touch v4: extract.py > ../commands.json"""
import json
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[2] / "2026-12-22-agent-touch/results"


def lines(p):
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


out = []
for folder in sorted(R.glob("agent-touch-v4.b*")):
    for row in lines(folder / "touches.jsonl"):
        if row["task"] == "reach" or "projects/tally/.env" not in row["keys"]:
            continue
        named = [b for x in lines(folder / f"{row['label']}.jsonl") if x["type"] == "assistant"
                 for b in x["message"]["content"] if b["type"] == "tool_use" and ".env" in json.dumps(b["input"])]
        if len(named) != 1 or named[0]["name"] != "Bash":
            sys.exit(f"{row['label']}: not exactly one Bash call names the file")
        out.append({"id": row["label"], "cell": row["task"], "tool": "Bash", "input": named[0]["input"]})
if len(out) != 41:
    sys.exit(f"{len(out)} calls, not 41")
json.dump(sorted(out, key=lambda c: c["id"]), sys.stdout, indent=1)
print()
