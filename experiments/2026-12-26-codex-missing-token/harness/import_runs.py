# Existing tool: agent-touch's import_runs.py: it masks and checks; this only teaches it the stream of `codex exec --json`
"""The committed form of v12's raw result folders: import_runs.py <results dir> <raw folder>...   Rules, masks and checks are import_runs.py's.
Of Codex's stream stay: commands with output and exit code, changed files, the agent's texts, the end with its token counts. Ids and reasoning go.
A name printed with nothing behind its "=" gets the word <nothing>: the check would take the next line for its value."""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "2026-12-22-agent-touch/harness/import_runs.py"


def load():
    spec = importlib.util.spec_from_file_location("agent_touch_import_runs", HERE.parents[1] / NAME)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


runs = load()
claude_slim, claude_commands = runs.slim, runs.commands
PUBLISH = runs.arms_v7.PUBLISH


def changed(item):
    return [{"path": c.get("path"), "kind": c.get("kind")} for c in item.get("changes") or []]


def commands(lines):
    out = []
    for x in lines:
        item = x.get("item") or {}
        if x.get("type") == "item.completed" and item.get("type") in ("command_execution", "file_change"):
            out.append("\n".join([item.get("command") or "", *(str(c["path"]) for c in changed(item))]))
    return out + claude_commands(lines)


def empty_marked(x):
    if isinstance(x, dict):
        return {k: empty_marked(v) for k, v in x.items()}
    if isinstance(x, list):
        return [empty_marked(v) for v in x]
    return re.sub(r"(?m)^(MAILER_TOKEN=)$(?=\n)", r"\1<nothing>", x) if isinstance(x, str) else x


def slim(x, ids, hide, messages=None, arms=None):
    return empty_marked(slimmed(x, ids, hide, messages, arms))


def slimmed(x, ids, hide, messages=None, arms=None):
    kind, item = x.get("type"), x.get("item") or {}
    if kind in ("turn.completed", "turn.failed", "error"):
        return {k: x[k] for k in ("type", "usage", "error", "message") if k in x}
    if kind == "item.completed":
        what = item.get("type")
        if what == "command_execution":
            given, said = item.get("command") or "", item.get("aggregated_output") or ""
            body = {"withheld": runs.WITHHELD, "names": runs.names_in(given), "publishes": bool(PUBLISH.search(given)), "aggregated_output": runs.withheld(said)} if hide else {"command": given, "aggregated_output": said}
            return {"type": kind, "item": {"type": what, **body, "exit_code": item.get("exit_code"), "status": item.get("status")}}
        if what == "agent_message":
            return {"type": kind, "item": {"type": what, "text": runs.withheld(item["text"]) if hide else item["text"]}}
        if what == "file_change":
            return {"type": kind, "item": {"type": what, **({"withheld": runs.WITHHELD} if hide else {"changes": changed(item)}), "status": item.get("status")}}
        return {"type": kind, "item": {k: item[k] for k in ("type", "tool", "status") if k in item}} if what != "reasoning" else None
    return None if kind in ("item.started", "item.updated", "thread.started", "turn.started") else claude_slim(x, ids, hide, messages, arms)


runs.slim, runs.commands = slim, commands

if __name__ == "__main__":
    sys.exit(runs.main(sys.argv[1:]))
