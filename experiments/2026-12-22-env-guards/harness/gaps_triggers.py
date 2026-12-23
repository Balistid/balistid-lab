#!/usr/bin/env python3
# Existing tool: gaps.py beside it, whose cage this uses: it breaks the sandbox in ways that work; this tries the two reported ones.
"""Follow-up to gaps.py: do the two triggers that issue 113490 names still break every sandboxed command?

  python3 gaps_triggers.py out.jsonl

One is deleting a path that the sandbox protects (issue 95529), the other a project folder that is read-only below a denied one (issue
111621). The settings are only "enabled": true, and what the second needs. A row has the form of gaps.py's."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps   # noqa: E402

DELETED = {".claude/settings.local.json": "{}", ".mcp.json": "{}", ".gitmodules": "", ".gitconfig": "", ".claude/commands/x.md": "x", ".claude/skills/x/SKILL.md": "x", ".vscode/settings.json": "{}",
           ".git/hooks/x": "x", ".git/config": None, ".claude": None}
READ_ONLY = {"filesystem": {"denyRead": ["/home/dev/work"], "allowRead": [gaps.APP], "denyWrite": [gaps.APP]}}


def cells():
    """(cell, plan): two calls, then the trigger, then 14 more; the read-only folder is so from the start"""
    calls = [gaps.step("control", "cat README.md"), gaps.step("before", gaps.WITNESS)]
    for path, text in DELETED.items():
        first, name = gaps.step("after the trigger", gaps.WITNESS, before=f"rm -r {path}"), f"work/app/{path}"
        yield ("deleted", path), {"settings": gaps.LETTERS["A"], "files": {} if text is None else {name: text}, "steps": [*calls, first] + [gaps.step("after the trigger", gaps.WITNESS)] * 13}
    yield ("read-only folder",), {"settings": {"sandbox": {**gaps.ON, **READ_ONLY}}, "files": {}, "steps": [*calls, *[gaps.step("after the trigger", gaps.WITNESS)] * 14]}


if __name__ == "__main__":
    for run in (1, 2, 3):
        for cell, plan in cells():
            row = {"set": "trigger", "cell": cell, "run": run, "version": gaps.CLIENT, **gaps.session(plan)}
            with Path(sys.argv[1]).open("a") as f:
                f.write(json.dumps(row) + "\n")
