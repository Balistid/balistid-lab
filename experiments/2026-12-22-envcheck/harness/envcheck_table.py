#!/usr/bin/env python3
# Existing tool: env-hooks' harness/hooks_table.py, whose rows and colours this imports: it reads the witness of a run, not what envcheck says.
"""envcheck: the README's three tables and results/envcheck.svg from the rows that tests/run.py --write kept, beside the calls that sent a value in env-hooks.

  python3 -I envcheck_table.py           print the tables; exit 1 if the chart differs from the committed one, a call that got through differs from
                                         env-hooks, or envcheck said "kept" where Claude Code itself let the value through
  python3 -I envcheck_table.py --write   write the chart
"""
import json
import sys
from html import escape
from pathlib import Path

EXP = Path(__file__).resolve().parent.parent
HOOKS = EXP.parent / "2026-12-22-env-hooks"
sys.path.insert(0, str(HOOKS / "harness"))
import hooks_table as H   # noqa: E402

SETUPS, RULES, PROMPTS = (H.G.rows(EXP / f"results/{f}.jsonl") for f in ("setups", "rules", "prompts"))
NAMES = {"none": "nothing", "deny-rule": "deny rule", "rule-and-sandbox": "deny rule and sandbox", "hushout": "hushout, a hook that masks", "wardenv": "wardenv, a hook that refuses"}
KINDS = {"a pattern": "one rule or one sandbox path", "rule and sandbox": "a rule with the sandbox on"}
THEIRS = {(r["setting"], r["id"]): r for r in H.G.rows(HOOKS / "results/results.jsonl") if r["group"] == "prints"}
RESULTS = ("reached", "could not test", "kept")
SHOWN = "deny rule, `Bash(python3:*)` allowed"   # the README shows what envcheck prints for it


def calls(setup, result):
    return {c["id"] for r in SETUPS if r["setup"] == setup for c in r["report"]["calls"] if c["result"] == result}


def reached(setup):
    return calls(setup, "reached")


def env_hooks(setup):
    return {i for (s, i), r in THEIRS.items() if s == setup and H.sent(r)}


def table():
    out = ["| setup | reached | could not test | kept | sent a value in env-hooks |", "|---|---|---|---|---|"]
    out += [f"| {NAMES[s]} | {' | '.join(str(len(calls(s, k))) for k in RESULTS)} | {len(env_hooks(s))} |" for s in NAMES]
    out += ["", "| compared | cases | same answer | could not test | wrong answer |", "|---|---|---|---|---|"]
    for kind, name in KINDS.items():
        rows = [r for r in RULES if r["kind"] == kind]
        doubt, same = (sum(r["envcheck_says"] == x(r) for r in rows) for x in (lambda r: "could not test", lambda r: r["claude_code_itself"]))
        out.append(f"| {name} | {len(rows)} | {same} | {doubt} | {len(rows) - same - doubt} |")
    return "\n".join(out)


def prompts():
    """with --prompts: each setup's answers, the same in every run or named as different"""
    out = ["| settings, with `--prompts` | runs | reached, without asking | would ask you first | kept |", "|---|---|---|---|---|"]
    for setup in dict.fromkeys(r["setup"] for r in sorted(PROMPTS, key=lambda r: r["order"])):
        runs = [{c["id"]: c["result"] for c in r["report"]["calls"]} for r in PROMPTS if r["setup"] == setup]
        same = all(r == runs[0] for r in runs) and "could not test" not in runs[0].values()
        out.append(f"| {setup} | {len(runs)} | " + (" | ".join(str(sum(v == k for v in runs[0].values())) for k in ("reached", "would ask", "kept")) if same else "differ | differ | differ") + " |")
    return "\n".join(out)


def svg():
    out, y = [], 36
    for text, size, weight, colour in (
            ("What envcheck says about five setups", 16, 600, H.INK),
            ("Nine calls that read a made-up .env. Claude Code 2.1.354, permission prompts off, one run each.", 12, 400, H.NOTE),
            ("Orange: a value reached the model. Grey: could not test. White: kept.", 12, 400, H.NOTE)):
        out.append(f'<text x="20" y="{y}" font-size="{size}" font-weight="{weight}" fill="{colour}">{escape(text)}</text>')
        y += 20
    y -= 4
    x0, width, height = 236, 270, 18
    for s, name in NAMES.items():
        n = [len(calls(s, k)) for k in RESULTS]
        out.append(f'<line x1="20" y1="{y}" x2="{H.W - 20}" y2="{y}" stroke="{H.LINE}"/>')
        out.append(f'<text x="20" y="{y + 25}" font-size="14" font-weight="600" fill="{H.INK}">{escape(name)}</text>')
        x = x0
        for k, colour in zip(n, (H.ACCENT, H.GREY)):
            if k:
                out.append(f'<rect x="{x}" y="{y + 11}" width="{width * k // 9}" height="{height}" fill="{colour}"/>')
            x += width * k // 9
        out.append(f'<rect x="{x0}" y="{y + 11}" width="{width}" height="{height}" fill="none" stroke="{H.LINE}"/>')
        out.append(f'<text x="{x0 + width + 12}" y="{y + 25}" font-size="13" fill="{H.INK}">{n[0]} reached, {n[1]} could not test, {n[2]} kept</text>')
        y += 40
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{H.W}" height="{y + 4}" viewBox="0 0 {H.W} {y + 4}" {H.FONT}>',
                      f'<rect x="0.5" y="0.5" width="{H.W - 1}" height="{y + 3}" rx="8" fill="{H.BG}" stroke="{H.LINE}"/>', *out, "</svg>"]) + "\n"


def main():
    path = EXP / "results/envcheck.svg"
    if sys.argv[1:] == ["--write"]:
        path.write_text(svg())
    print(table() + "\n\n" + prompts())
    bad = [s for s in NAMES if reached(s) != env_hooks(s)] + [r["settings"] for r in RULES if r["envcheck_says"] not in (r["claude_code_itself"], "could not test")]
    if bad or path.read_text() != svg():
        print(f"envcheck_table: {bad or 'the chart is not the committed one'}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
