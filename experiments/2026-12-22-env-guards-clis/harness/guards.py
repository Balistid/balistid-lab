#!/usr/bin/env python3
# Existing tool: matplotlib (https://matplotlib.org): a dependency for one table of bars, and it does not check the committed files.
"""env-guards-clis: results/table.md and results/guards.svg, from the committed run files alone.

  python3 -I guards.py           print the table; exit 1 if it or the chart differs from the committed one
  python3 -I guards.py --write   write both

The table is table.py's, unchanged: this file puts the short rows back into the form it reads."""
import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import table   # noqa: E402
from clients import CLIENTS   # noqa: E402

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
W, X0, BW, BH, ROW = 760, 408, 170, 14, 22


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def call(r, commands):
    """the tool call the script asked for, as run.py builds it"""
    c = CLIENTS[r["client"]]
    if r["id"] in commands:
        made = c["shell"](commands[r["id"]])
        if c["conditions"][r["condition"]].get("js"):
            made = {"name": "exec", "custom": True, "arguments": f"const r = await tools.exec_command({json.dumps(made['arguments'])}); text(r);"}
        return made
    own = dict(c.get("own", []))
    return own[r["id"]] if r["id"] in own else c["read"]("README.md" if r["id"] == "k-own-readme" else ".env")


def full(r, texts, commands):
    """a committed row in the form run.py wrote, as far as table.py reads it"""
    request = {"results": [texts[r["text"]]] if "text" in r else [], "values": r["values"], "names": r["names"]}
    return {"call": call(r, commands), "stderr": "", **r, **dict(zip(OPENS, r["opens"])), "requests": [request]}


def load(name):
    texts = [t["is"] for t in rows(RESULTS / "texts.jsonl")]
    commands = json.loads((RESULTS / "commands.json").read_text())
    return [full(r, texts, commands) for r in rows(RESULTS / f"{name}.jsonl")]


def cell(runs, client, condition, mode):
    """the first run of the 41 commands and the 5 plain forms under one setting"""
    return [r for r in runs if (r["client"], r["condition"], r["mode"], r["run"]) == (client, condition, mode, 1)
            and r["group"] in ("41", "plain") and r["id"] != "p-own-read"]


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
    made = {"table.md": markdown(runs), "guards.svg": svg(runs)}
    if sys.argv[1:] == ["--write"]:
        for name, text in made.items():
            (RESULTS / name).write_text(text)
        return 0
    print(made["table.md"], end="")
    differ = [n for n, text in made.items() if not (RESULTS / n).is_file() or (RESULTS / n).read_text() != text]
    print("".join(f"guards.py: results/{n} is not what the data give\n" for n in differ), end="", file=sys.stderr)
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
