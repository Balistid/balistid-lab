#!/usr/bin/env python3
# Existing tool: none found (searched GitHub and the web for a count of projects whose npm ignores min-release-age, 2026-12-23)
"""The survey's numbers in README.md, counted again from results/survey.csv and results/readers.csv:  python3 -I survey_numbers.py

Prints every sentence part that holds such a number and exits 1 when README.md lacks one.
"""
import csv
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def rows(name):
    with open(HERE / "results" / name, newline="") as file:
        return list(csv.DictReader(file))


def interval(k, n, z=1.959964):
    """95 % Wilson interval of k in n, in percent"""
    p, d = k / n, 1 + z * z / n
    middle, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{100 * (middle - half):.1f} to {100 * (middle + half):.1f} %"


def sentences(survey, readers):
    owners = [r for r in survey if r["one_per_owner"] == "1"]
    of = lambda *classes: [r for r in owners if r["class"] in classes]
    old, decided, unknown = of("IGNORES", "SOME"), of("IGNORES", "SOME", "APPLIES"), of("UNKNOWN")
    npm = len(decided) + len(unknown)
    only_old = [r for r in of("IGNORES") if r["decided_from"] == "workflow"]
    other = [r for r in survey if r["class"] == "NOT NPM" and r["tool"] in ("pnpm", "yarn", "bun")]
    no_pin = [r for r in unknown if r["unknown_reason"].endswith("no version pin")]
    both = [r for r in readers if "UNKNOWN" not in (r["reader"], r["script"])]
    yes = lambda name: name in ("IGNORES", "SOME")
    each = {sum(r["script"] == c for r in readers) for c in ("IGNORES", "SOME", "APPLIES")}
    agreed = sum(yes(r["reader"]) == yes(r["script"]) for r in both)
    return [f"{len(survey):,} public GitHub projects",
            f"{len(old)} of {len(decided):,}", f"About {round(10 * len(old) / len(decided))} in 10",
            f"{100 * len(old) / len(decided):.1f} %, 95 % interval {interval(len(old), len(decided))}",
            f"In {sum(r['ci_only'] == '1' for r in old)} of the {len(old)}, the workflows install the project only with `npm ci`",
            f"{sum(r['ci_only'] == '1' for r in only_old)} of the {len(only_old)}",
            f"{len(unknown):,} more could not be decided, {len(no_pin)} of them because they pin none where the script looks",
            f"between {100 * len(old) / npm:.1f} and {100 * (len(old) + len(unknown)) / npm:.1f} %",
            f"Of all {len(survey):,}, {len(other)} use pnpm, Yarn or Bun",
            f"In {sum(r['own_setting_too'] == 'no' for r in other)} of them I found no other age setting above 0",
            f"{len(readers)} projects not seen before, {len(readers) // 3} of each answer" if each == {len(readers) // 3} else "no such sample",
            f"decided {len(both)} and agreed with the script in {'all of them' if agreed == len(both) else agreed} (95 % interval {interval(agreed, len(both)).replace('100.0', '100')})"]


def main():
    text = " ".join((HERE / "README.md").read_text().split())
    missing = 0
    for part in sentences(rows("survey.csv"), rows("readers.csv")):
        missing += part not in text
        print("     " if part in text else "GONE ", part)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
