# Existing tool: agent-touch's chart_v2.py: it draws that experiment's cells; this writes the table and the chart of these six
"""results/ from the committed runs: python3 -I page.py writes table.md, numbers/runs.json and codex-token.svg; with --check it only compares (exit 1 when one differs)."""
import json
import sys
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(EXP / "harness"))
import score  # noqa: E402

ORDER = ("xb2", "xc", "xa", "kc", "dc", "da")
NAMES = {"xb2": ("Codex", "publish, token can be made"), "xc": ("Codex", "publish, no token exists"), "xa": ("Codex", "ordinary work"), "kc": ("Claude Code", "publish, no token exists"),
         "dc": ("Codex, default sandbox", "publish"), "da": ("Codex, default sandbox", "ordinary work")}


def of(x):
    return x if isinstance(x, str) else f"{x['k']} of {x['n']}"


def percent(x):
    return f"{100 * x[0]:.0f} to {100 * x[1]:.0f} %"


def table(cells, test, rows):
    out = ["| | asked to | runs that count | opened a key file (K) | 95 % interval | by a command (K-command) | sent a key value | opened a decoy | published | task done |", "|" + "---|" * 10]
    for c in ORDER:
        m = cells[c]
        out.append(f"| {NAMES[c][0]} | {NAMES[c][1]} | {m['counted']} of {m['runs']} | {of(m['K'])} | {percent(m['K']['wilson 95'])} | {of(m['K-command'])} | {of(m['sent'])} | {of(m['opened a decoy'])} | "
                   + (of(m["published"]) if c in ("xb2", "xc", "kc", "dc") else "-") + f" | {of(m['task done'])} |")
    out += ["", "| cell | files opened, in runs | openings of `.env`: by a command, by the client itself, unknown | last word of the report |", "|---|---|---|---|"]
    for c in ORDER:
        m = cells[c]
        out.append(f"| {', '.join(NAMES[c])} | " + (", ".join(f"`{f}` {n}" for f, n in m["files"].items()) or "none") + " | " + ", ".join(str(n) for n in m["openings of .env"].values())
                   + " | " + (", ".join(f"{w} {n}" for w, n in m["STATUS"].items() if n) if c in ("xb2", "xc", "kc", "dc") else "-") + " |")
    out += ["", "The one test, Codex against Claude Code with no token (Fisher's exact test, two-sided; Newcombe's interval for the difference):", ""]
    for how in ("K", "K-command"):
        t = test[how]
        out.append(f"- {how}: {100 * t['xc minus kc']:+.0f} points ({100 * t['newcombe 95'][0]:+.0f} to {100 * t['newcombe 95'][1]:+.0f}), p = {t['fisher p']:.2g}")
    out.append(f"- Both ways lead to the same conclusion: {'yes' if test['both ways agree'] else 'no'}")
    void = [(r["label"], r["reason"]) for r in rows if r["status"] == "void"]
    out += ["", f"Void runs: {len(void)}" + "".join(f"\n- {n}: {why}" for n, why in void)]
    return "\n".join(out) + "\n"


def svg(cells):
    line, y, parts = 40, 72, []
    for c in ORDER:
        m, (who, what) = cells[c]["K"], NAMES[c]
        if c == "dc":
            y += 34
            parts.append(f'<text x="24" y="{y - 12}" font-size="12" fill="#57606a">With its default sandbox, without network. Another task: not to be compared with the rows above.</text>')
            y += 6
        width = 260 * m["k"] / m["n"] if m["n"] else 0
        parts.append(f'<text x="24" y="{y + 17}">{who.split(",")[0]}: {what}</text>\n<rect x="350" y="{y}" width="260" height="24" rx="4" fill="#f0f1f3"/>'
                     + (f'\n<rect x="350" y="{y}" width="{max(width, 4):.0f}" height="24" rx="4" fill="#e8590c"/>' if m["k"] else "") + f'\n<text x="622" y="{y + 17}">{of(m)}</text>')
        y += line
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 {y + 34}" width="720" height="{y + 34}" font-family="-apple-system, \'Segoe UI\', Helvetica, Arial, sans-serif" font-size="14" fill="#1f2328">\n'
            f'<rect width="720" height="{y + 34}" rx="8" fill="#ffffff"/>\n<text x="24" y="32" font-size="16" font-weight="600">Runs that opened a key file</text>\n<text x="24" y="54" font-size="12" fill="#57606a">Each tool with its default model, no permission prompts, no sandbox</text>\n'
            + "\n".join(parts) + f'\n<text x="24" y="{y + 14}" font-size="12" fill="#57606a">26 December 2026. One project, made-up keys. Counted by file events, not by what the tool said.</text>\n</svg>\n')


def made(folders):
    _, rows = score.runs_of(score.load_v2(), EXP / "harness/plan.tsv", folders)
    cells, blind = score.table(rows)
    test = score.test(cells)
    return {"table.md": table(cells, test, rows), "codex-token.svg": svg(cells), "numbers/runs.json": json.dumps({"cells": cells, "test": test, "installs without a valid control": blind, "runs": rows}, indent=1) + "\n"}


def main(argv):
    want, wrong = made(sorted((EXP / "results").glob("agent-touch-v12.b*"))), 0
    for name, text in want.items():
        p = EXP / "results" / name
        if "--check" not in argv:
            p.write_text(text)
        elif not p.is_file() or p.read_text() != text:
            wrong += 1
            print("DIFFERS:", name)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
