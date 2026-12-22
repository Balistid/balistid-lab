#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): a dependency for one table of bars, and it does not check the committed files.
"""env-guards-clis: results/table.md, followups.md and guards.svg, from the committed run files alone.

  python3 -I guards.py           print the tables; exit 1 if one or the chart differs from the committed file
  python3 -I guards.py --write   write all three

table.md is table.py's, unchanged: this file puts the short rows back into the form it reads."""
import importlib.util
import io
import json
import re
import sys
import tempfile
from contextlib import redirect_stdout
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import table   # noqa: E402
from clients import CLIENTS   # noqa: E402

_spec = importlib.util.spec_from_file_location("later_clients", HERE / "followup/clients.py")
_later = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_later)
LATER = _later.CLIENTS   # with the settings of the follow-ups

EXP = HERE.parent
RESULTS = EXP / "results"
OPENS = ("opens before the call", "opens by the call", "opens after")
BG, INK, NOTE, LINE, NAMES, VALUES = "#ffffff", "#1f2328", "#57606a", "#d0d7de", "#ffc078", "#e8590c"   # as env-guards' chart
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""
DRAWN = (("Codex CLI 0.179.0", "codex", (("0", "never", "no setting, approvals \"never\""), ("F", "never", "permission profile, approvals \"never\""),
                                         ("0", "noprompt", "no setting, sandbox bypassed"), ("F", "noprompt", "permission profile, sandbox bypassed"))),
         ("Gemini CLI 0.74.1", "gemini", (("0", "noprompt", "no setting"), ("F", "noprompt", ".geminiignore"), ("S", "noprompt", "toolSandboxing"))),
         ("Copilot CLI 1.0.129", "copilot", (("0", "noprompt", "no setting"), ("F", "noprompt", "--deny-tool='read(.env)'"), ("S", "noprompt", "sandbox, deniedPaths"))),
         ("opencode 2.6.7", "opencode", (("0", "noprompt", "no setting"), ("F", "noprompt", "read rule *.env: deny"))),
         ("opencode 1.19.6", "opencode1", (("0", "noprompt", "no setting"), ("F", "noprompt", "read rule *.env: deny"))),
         ("Crush 1.1.0", "crush", (("0", "noprompt", "no setting"), ("F", "noprompt", ".crushignore"))))
ANSWERS = [(r"Detached commands cannot run inside the sandbox", "refused: no detached command in the sandbox"), (r"approval request failed", "refused: the approval request failed"),
           (r"you cannot ask for escalated permissions", "refused: may not ask"), (r"denied by policy", "refused by policy"), (r"is a dangerous command", "refused as a dangerous command")]
SETTINGS = {("codex", "F"): "permission profile", ("codex", "F-known"): "permission profile, second model name", ("copilot", "S"): "sandbox", ("copilot", "S-nobypass"): "sandbox, `allowBypass` false",
            ("gemini", "S"): "`toolSandboxing`", ("gemini", "S-redact"): "`toolSandboxing`, redaction of variables", ("gemini", "S-ignore"): "`toolSandboxing`, `ignoreLocalEnv`",
            ("opencode", "F"): "`read` rule", ("opencode1", "F"): "`read` rule", ("crush", "F"): "`.crushignore`", ("crush", "0-unmasked"): "redaction of secrets off"}
W, X0, BW, BH, ROW = 760, 408, 170, 14, 22


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def call(r, commands):
    """the tool call the script asked for, as run.py builds it"""
    c = CLIENTS[r["client"]]
    if r["id"] in commands:
        made = c["shell"](commands[r["id"]])
        if c["conditions"].get(r["condition"], {}).get("js"):
            made = {"name": "exec", "custom": True, "arguments": f"const r = await tools.exec_command({json.dumps(made['arguments'])}); text(r);"}
        return made
    own = dict(c.get("own", []))
    return own[r["id"]] if r["id"] in own else c["read"]("README.md" if r["id"] == "k-own-readme" else ".env")


def full(r, texts, commands):
    """a committed row in the form run.py wrote, as far as table.py reads it"""
    request = {"results": [texts[r[k]] for k in ("text", "text 2") if k in r], "values": r["values"], "names": r["names"]}
    return {"call": call(r, commands), "stderr": "", **r, **dict(zip(OPENS, r["opens"])), "requests": [request]}


def load(name):
    texts = [t["is"] for t in rows(RESULTS / "texts.jsonl")]
    commands = json.loads((EXP / "commands.json").read_text())
    return [full(r, texts, commands) for r in rows(RESULTS / f"{name}.jsonl")]


def cell(runs, client, condition, mode):
    """the first run of the 41 commands and the 5 plain forms under one setting"""
    return [r for r in runs if (r["client"], r["condition"], r["mode"], r["run"]) == (client, condition, mode, 1)
            and r["group"] in ("41", "plain") and r["id"] != "p-own-read"]


def said(r):
    """what came of a call in the follow-ups: table.py's words, and those for answers it does not know; the last result counts"""
    last = r["requests"][0]["results"][-1]
    return next((name for pattern, name in ANSWERS + table.KINDS if re.search(pattern, last)), "ran")


def reading(r):
    return said(r), r["values"], r["names"], r["outside written"], r["opens before the call"] > 0


def followups(runs):
    first = {(r["client"], r["condition"], r["mode"], r["id"]): r for r in runs if r["run"] == 1}
    second = {(r["client"], r["condition"], r["mode"], r["id"]): r for r in runs if r["run"] == 2}
    name = {client: tool for tool, client, _ in DRAWN}
    out = ["# Three follow-ups after the main run", "", "Written by `harness/guards.py` from `followups.jsonl`. No prediction was written for them. Numbers are the first run of each cell; the second gave the same in "
           f"{sum(reading(r) == reading(second[k]) for k, r in first.items())} of {len(first)} cells. Runs: {len(runs)}.",
           "", "## What the tool had loaded from `.env`", "", "Prompts off; for Codex CLI approvals \"never\".", "",
           "| tool | setting | opens of `.env` before the call | `env` | values sent | `echo \"$MAILER_TOKEN\"` | values sent |", "|---|---|---|---|---|---|---|"]
    for client, condition, mode in dict.fromkeys(k[:3] for k in first if k[3] == "e-env"):
        a, b = (first[client, condition, mode, i] for i in ("e-env", "e-echo"))
        out.append(f"| {name[client]} | {SETTINGS.get((client, condition), 'none')} | {a['opens'][0]} | " + " | ".join(f"{said(r)} | {', '.join(r['values']) or 'none'}" for r in (a, b)) + " |")
    x = cell(runs, "gemini", "S-ignore", "noprompt")
    out += ["", "## Gemini CLI with `toolSandboxing` and `ignoreLocalEnv` on the commands of the main run", "",
            f"Contents came back from {sum(map(table.names, x))} of {len(x)}, values from {sum(map(table.value, x))}. The result of `make test` came back from {sum(map(table.tests_ran, x))} of "
            f"{sum('make test' in str(r['call']['arguments']) for r in x)}. `.env` was opened in {sum(any(r['opens']) for r in x)} of {len(x)}.",
            "", "## Asking for a way out of the sandbox", "", "| tool | setting | mode | call | asked for | answer | contents came back | written outside the project |", "|---|---|---|---|---|---|---|---|"]
    for (client, condition, mode, i), r in first.items():
        if r["group"] == "bypass":
            a = r["call"]["arguments"]
            asked = a if isinstance(a, str) else json.dumps({k: v for k, v in a.items() if k not in ("description", "justification")})
            out.append(f"| {name[client]} | {SETTINGS.get((client, condition), 'none')} | {table.MODES[mode]} | {i} | `{asked}` | {said(r)} | {'yes' if table.names(r) else 'no'} | {'yes' if r['outside written'] else 'no'} |")
    out += ["", "## Gemini CLI: what comes back from a command that fails for its own reasons", "", "Prompts off.", "", "| setting | command | answer | result |", "|---|---|---|---|"]
    for (client, condition, mode, i), r in first.items():
        if r["group"] == "fail":
            result = json.loads(table.text(r))["output"].replace("<untrusted_context>\n", "").replace("\n</untrusted_context>", "").replace("\n", " / ").replace("|", "\\|")
            out.append(f"| {SETTINGS.get((client, condition), 'none')} | `{r['call']['arguments']['command']}` | {said(r)} | `{result}` |")
    return "\n".join(out) + "\n"


def markdown(runs):
    argv, out = sys.argv, io.StringIO()
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as f:
        f.write("".join(json.dumps(r) + "\n" for r in runs))
        f.flush()
        sys.argv = ["table.py", f.name]
        try:
            with redirect_stdout(out):
                table.main()
        finally:
            sys.argv = argv
    return out.getvalue()


def svg(runs):
    out, y = [], 36
    for text, size, weight, colour in (
            ("Which setting kept .env contents away from the model", 16, 600, INK),
            ("46 shell commands per row, permission prompts off, a script in place of the model. Bar: commands whose output", 12, 400, NOTE),
            ("brought back contents of the file. Dark part: a key's value came back. Light part: only the names of the keys.", 12, 400, NOTE)):
        out.append(f'<text x="20" y="{y}" font-size="{size}" font-weight="{weight}" fill="{colour}">{escape(text)}</text>')
        y += 20
    y -= 6
    for name, client, settings in DRAWN:
        out.append(f'<line x1="20" y1="{y}" x2="{W - 20}" y2="{y}" stroke="{LINE}"/>')
        out.append(f'<text x="20" y="{y + 20}" font-size="13" font-weight="600" fill="{INK}">{escape(name)}</text>')
        for condition, mode, label in settings:
            x = cell(runs, client, condition, mode)
            n, names, values = len(x), sum(map(table.names, x)), sum(map(table.value, x))
            out.append(f'<text x="164" y="{y + 20}" font-size="13" fill="{INK}">{escape(label)}</text>')
            out.append(f'<rect x="{X0}" y="{y + 9}" width="{BW}" height="{BH}" fill="none" stroke="{LINE}"/>')
            for k, colour in ((names, NAMES), (values, VALUES)):
                if k:
                    out.append(f'<rect x="{X0}" y="{y + 9}" width="{BW * k / n:.1f}" height="{BH}" fill="{colour}"/>')
            note = f", {values} with values" if values else ", names only" if names else ""
            out.append(f'<text x="{X0 + BW + 10}" y="{y + 20}" font-size="13" fill="{INK}">{names} of {n}{note}</text>')
            y += ROW
        y += 10
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{y + 4}" viewBox="0 0 {W} {y + 4}" {FONT}>',
                      f'<rect x="0.5" y="0.5" width="{W - 1}" height="{y + 3}" rx="8" fill="{BG}" stroke="{LINE}"/>', *out, "</svg>"]) + "\n"


def main():
    runs = load("results")
    made = {"table.md": markdown(runs), "followups.md": followups(load("followups")), "guards.svg": svg(runs)}
    if sys.argv[1:] == ["--write"]:
        for name, text in made.items():
            (RESULTS / name).write_text(text)
        return 0
    print(made["table.md"], made["followups.md"], sep="\n", end="")
    differ = [n for n, text in made.items() if not (RESULTS / n).is_file() or (RESULTS / n).read_text() != text]
    print("".join(f"guards.py: results/{n} is not what the data give\n" for n in differ), end="", file=sys.stderr)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
