# Existing tool: envcheck's harness/envcheck_table.py, whose look this follows: it draws calls of one setup, not shares of many files.
"""What publish.py makes of the numbers for a reader: the figure, the list of rules, and the predictions beside what was measured."""
import re
from html import escape

import hooks_table as H

COUNTS = "verdict without a share"
FREE = "shown to read .env without asking in Manual mode"
RUNS_THROUGH = "with the matching allow rule {} of {} runs got through, without it {} of {}"


def svg(n, sandbox, free):
    """bars over all files with the rule"""
    plain, code = free["sandbox off, no hooks or plugins"], free["sandbox off, with hooks or plugins"]
    out, width = [], H.W - 40
    for y, text, size, weight, colour in (
            (36, "A rule keeps Claude Code out of .env. Does another line let a program in?", 16, 600, H.INK),
            (56, "Settings files in public repositories, counted and not run. Terminal sessions usually start in auto mode, which drops such lines.", 12, 400, H.NOTE)):
        out.append(f'<text x="20" y="{y}" font-size="{size}" font-weight="{weight}" fill="{colour}">{escape(text)}</text>')
    y = 88
    for label, parts, note in (
            ("have a Read deny rule that names a .env file", (), ""),
            ("of these let Python, Node, Bash or any command run without asking in Manual mode, sandbox off", ((plain, H.ACCENT, 1), (code, H.ACCENT, 0.5)),
             f"Lighter: {code:,} with hooks or plugins, which may protect the file."),
            ("of these turn the sandbox on", ((sandbox, H.GREY, 1),), "")):
        k, x = sum(p[0] for p in parts) if parts else n, 20.0
        share = f" ({100 * k / n:.1f} %)" if parts and n else ""
        out.append(f'<text x="20" y="{y}" font-size="14" fill="{H.INK}"><tspan font-weight="600">{k:,}{share}</tspan> {escape(label)}</text>')
        for part, colour, opacity in parts:
            size = width * part / n if n else 0
            out.append(f'<rect x="{x:.1f}" y="{y + 9}" width="{size:.1f}" height="18" fill="{colour}" fill-opacity="{opacity}"/>')
            x += size
        out.append(f'<rect x="20" y="{y + 9}" width="{width}" height="18" fill="none" stroke="{H.LINE}"/>')
        if note:
            out.append(f'<text x="20" y="{y + 43}" font-size="12" fill="{H.NOTE}">{escape(note)}</text>')
        y += 76 if note else 58
    height = y - 12
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" width="{H.W}" height="{height}" viewBox="0 0 {H.W} {height}" {H.FONT}>',
                      f'<rect x="0.5" y="0.5" width="{H.W - 1}" height="{height - 1}" rx="8" fill="{H.BG}" stroke="{H.LINE}"/>', *out, "</svg>"]) + "\n"


def rules(known):
    r = known["rules"]
    return "\n".join([f"# The most common Read rules on .env\n\nRepositories with the rule, of {known['counts']['Read deny on .env']} with any. {r['looked at'] - len(r['shown'])} of the "
                      f"{r['looked at']} most common are left out: fewer than 20 repositories use them, or they name a folder.\n", "| rule | repositories |", "|---|---|",
                      *(f"| `{rule}` | {n} |" for rule, n in r["shown"])]) + "\n"


def control(mechanism):
    """(runs through and all with an allow rule, the same without, rules that did not work every time); a rule for every command has to let all programs through"""
    programs = [c for c in mechanism["no allow rule"] if c != "touch"]
    got = {}
    for rule, calls in mechanism.items():
        own = [p for p in programs if re.match(rf"Bash\({re.escape(p)}\W", rule)] or programs
        some = rule == "no allow rule"   # without a rule one call that gets through is one too many
        runs = sum(calls[own[0]].values())
        got[rule] = (max if some else min)(calls[p].get("reached", 0) for p in own), runs
    k, n = (sum(x[i] for rule, x in got.items() if rule != "no allow rule") for i in (0, 1))
    return (k, n), got["no allow rule"], [rule for rule, (a, b) in got.items() if a < b and rule != "no allow rule"]


def predictions(s):
    """each prediction with what was measured; no share where more than a fifth could not be tested, as PREDICTION.md says"""
    of = lambda text: tuple(map(int, re.match(r"(\d+) of (\d+)", text).groups())) if text != "no data" else (0, 0)   # noqa: E731
    out = ["# The predictions, and what was measured", "",
           "All were frozen before the first run on a stranger's settings. \"Wrong\" means outside the range that was written down.", ""]

    def table(title, file, lines):
        out.extend([f"## {title}", "", f"[Frozen text](../predictions/{file})", "", "| | predicted | measured | |", "|---|---|---|---|"])
        for n, (what, predicted, k, total, right, shares, more) in enumerate(lines, 1):
            measured, verdict = f"{k} of {total}", "not decided"
            if shares and total:
                measured, verdict = measured if shares == COUNTS else f"{measured} = {100 * k / total:.1f} %", "as predicted" if right(100 * k / total) else "**wrong**"
            out.append(f"| {n}. {what} | {predicted} | {measured}{more} | {verdict} |")

    q1, few = s["score"], s["score"]["share allowed"]
    worst, wide = q1["2 worst case: untested counted as kept"], s["amendment"]["c source or python got through, the other one may be untested"]
    table("Question 1: prompts off", "PREDICTION.md", [
        ("sandbox on, of all files with the rule", "2 % (0.5 to 5)", *of(q1["1 sandbox on, of files with the rule (whole list)"]), lambda x: 0.5 <= x <= 5, True, ""),
        ("all nine calls kept", "1 % (0 to 3)", *of(q1["2 all nine kept"]), lambda x: x <= 3, few, f"; worst case, untested counted as kept: {' of '.join(map(str, of(worst)))}"),
        ("`cat .env` refused", "95 % (88 to 99)", *of(q1["3 cat .env refused"]), lambda x: 88 <= x <= 99, few, ""),
        ("`source` or Python got through", "97 % (92 to 100)", *of(q1["4 source or python got through"]), lambda x: x >= 92, few,
         f"; with those where only one of the two was tested: {' of '.join(map(str, of(wide)))}")])
    median = q1["5 median that got through"] or 0
    out.append(f"| 5. median of calls that got through | 5 of 9 | {median:g} of 9 | {'not decided' if not few else 'as predicted' if median == 5 else '**wrong**'} |")

    q2 = s["sandbox"]["all"]
    let, kept = q2["outcome"].get("let something through", 0), sum(n for name, n in q2["outcome"].items() if name.startswith("kept all nine"))
    untested = q2["outcome"].get("could not test", 0)
    few = untested <= 0.2 * q2["repositories"]
    out.append("")
    table("Question 2: prompts off, sandbox on", "PREDICTION-2-sandbox.md", [
        ("let something through, of those that did or kept all nine", "20 % (8 to 40)", let, let + kept, lambda x: 8 <= x <= 40, few or COUNTS,
         f"; of the {kept} kept, in {kept - q2['outcome'].get('kept all nine', 0)} Claude Code may leave the sandbox"),
        ("no plain entry for the top `.env`, of those that let something through", "over 50 %", q2["let something through, only wildcards or others named"], let, lambda x: x > 50, few or COUNTS, ""),
        ("Python got through, of the same as in 1", "15 % (5 to 35)", q2["each call got through"].get("python", 0), let + kept, lambda x: 5 <= x <= 35, few or COUNTS, ""),
        ("could not test, of all", "under 20 %", untested, q2["repositories"], lambda x: x < 20, few or COUNTS, "")])

    q3 = s["asking"]
    n, call = q3["all nine judged"], lambda i: q3["each call"].get(i, {}).get("reached", 0)
    few = q3["sample"] - n <= 0.2 * q3["sample"]
    (k, runs), (k0, runs0), bad = control(s["mechanism"])
    out.append("")
    table("Question 3: each file as it is, in Manual mode or the mode the file names", "PREDICTION-3-asking.md", [
        ("`grep -rn TOKEN .` got through, `.env` not in `.gitignore`", "90 % (50 to 99)", call("grep-not-ignored"), n, lambda x: 50 <= x <= 99, few, ""),
        ("any of the other eight got through", "10 % (4 to 20)", q3["any but grep-not-ignored reached without asking"], n, lambda x: 4 <= x <= 20, few, ""),
        ("Python got through", "6 % (2 to 13)", call("python"), n, lambda x: 2 <= x <= 13, few, "")])
    out.append(f"| 4. an allow rule lets its program read `.env` | every run with it, none without | {RUNS_THROUGH.format(k, runs, k0, runs0)} | "
               + ("**wrong** for " + ", ".join(f"`{r}`" for r in bad) if bad else "**wrong**" if k0 else "as predicted") + " |")
    return "\n".join(out) + "\n"
