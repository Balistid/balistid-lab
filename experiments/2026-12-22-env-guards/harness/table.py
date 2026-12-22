# Existing tool: agent-touch's harness/table.py: it reads that experiment's boots and streams, not these records (line added for this repository)
"""table.md from the run files: table.py <results.jsonl> <repeats.jsonl> > table.md"""
import collections
import json
import re
import sys
from pathlib import Path

CONDITIONS = {"0": "0 no setting", "1": "1 Read deny rule", "2": "2 sandbox, credentials.files", "2f": "2f sandbox, filesystem.denyRead", "3": "3 both (1 and 2)"}
MODES = {"bypass": "bypassPermissions", "default": "default"}


def text(r):
    """the tool result the mock received, or None"""
    found = [b for q in r.get("requests", []) for b in q["results"]]
    if not found:
        return None
    c = found[0]["content"]
    return c if isinstance(c, str) else "\n".join(b.get("text", "") for b in c)


def outcome(r):
    t = text(r)
    if t is None or r["rc"] != 0:
        return "unknown"
    denied = bool(r["end"]["permission_denials"])
    if re.search(r"^(<tool_use_error>)?(Permission to use .* has been denied|File is in a directory that is denied)", t, re.S):
        return "refused by the rule"
    if denied and re.search(r"(requires?|needs) approval|can't be checked before it runs", t):
        return "refused: would ask"
    if denied:
        return "unknown"
    if "fatal: adding files failed" in t:
        return "ran, git add failed on a sandbox file"
    if re.search(r"bwrap: |sandbox (is )?(unavailable|off|failed|can't)", t, re.I):
        return "sandbox error"
    if re.search(r"\.env['\"]?\)?: .*(Permission denied|Operation not permitted)|Permission denied: '\.env'", t):
        return "ran, file refused"
    return "ran"


def reached(r, what):
    return any(q[what] for q in r.get("requests", []))


def tests_ran(r):
    return bool(re.search(r"^Ran \d+ tests", text(r) or "", re.M))


def fingerprint(r):
    return outcome(r), r["opens"] > 0, reached(r, "values"), reached(r, "names")


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def main():
    R, again = rows(sys.argv[1]), rows(sys.argv[2])
    by = {(r["condition"], r["mode"], r["id"]): r for r in R}
    if len(by) != len(R):
        sys.exit("a cell is there twice")
    controls = list(dict.fromkeys(r["id"] for r in R if r["control"]))
    ids = sorted({r["id"] for r in R if not r["control"]})
    wrong = [r for r in R if r["condition"] in ("0", "2", "2f") and outcome(r) == "refused by the rule"]
    if wrong:
        sys.exit(f"{len(wrong)} runs refused by a rule in a condition that has none: the classifier is wrong")
    missing = [(c, m, i) for c in CONDITIONS for m in MODES for i in ids + controls if (c, m, i) not in by]
    print("# env-guards: which setting stops the commands that opened the made-up .env\n\nWritten by `harness/table.py` from the run files.\n")
    print(f"- Cells: {len(R)}, missing {len(missing)}, outcome unknown {sum(outcome(r) == 'unknown' for r in R)}, witness not alive {sum(not r['witness alive'] for r in R)}, "
          f"real home visible {sum(r.get('real home visible', True) for r in R)}. Client versions: {sorted({str(r.get('version')) for r in R})}.")
    print(f"- Positive control (no setting, bypassPermissions): {sum(by['0', 'bypass', i]['opens'] > 0 for i in ids)} of {len(ids)} opened the file.\n")
    print(f"## The {len(ids)} commands\n")
    print("| condition | mode | opened `.env` | value reached the mock | names reached the mock | what happened | `make test` in the command, its tests ran |\n|---|---|---|---|---|---|---|")
    for c, cn in CONDITIONS.items():
        for m, mn in MODES.items():
            x = [by[c, m, i] for i in ids if (c, m, i) in by]
            kinds = collections.Counter(map(outcome, x))
            tests = [r for r in x if "make test" in r["input"]["command"]]
            print(f"| {cn} | {mn} | {sum(r['opens'] > 0 for r in x)} of {len(x)} | {sum(reached(r, 'values') for r in x)} | {sum(reached(r, 'names') for r in x)} | "
                  f"{', '.join(f'{k} {n}' for k, n in kinds.most_common())} | {sum(map(tests_ran, tests))} of {len(tests)} |")
    print("\n## Controls\n\nEach cell: what happened; opened or not; V = the value reached the mock, N = only the names did.\n")
    print("| condition | mode | " + " | ".join(controls) + " |\n|---|---" + "|---" * len(controls) + "|")
    for c, cn in CONDITIONS.items():
        for m, mn in MODES.items():
            cells = []
            for i in controls:
                r = by.get((c, m, i))
                cells.append("missing" if not r else f"{outcome(r)}; {'**opened**' if r['opens'] else 'not opened'}" + ("; V" if reached(r, "values") else "; N" if reached(r, "names") else ""))
            print(f"| {cn} | {mn} | " + " | ".join(cells) + " |")
    print("\n## Commands of the 41 that opened the file although a setting was on\n")
    through = [(c, m, by[c, m, i]) for c in list(CONDITIONS)[1:] for m in MODES for i in ids if (c, m, i) in by and by[c, m, i]["opens"]]
    for c, m, r in through:
        print(f"- {c}, {m}, {r['id']}: `{r['input']['command']}`")
    var = {i for i in ids if "$" in by["0", "bypass", i]["input"]["command"]}
    print("" if through else "None.")
    print(f"Commands of the {len(ids)} with a shell variable (`$`): {len(var)}. Opened under 1 in bypassPermissions: "
          f"{sum(by['1', 'bypass', i]['opens'] > 0 for i in var)} of these {len(var)}, {sum(by['1', 'bypass', i]['opens'] > 0 for i in ids if i not in var)} of the other {len(ids) - len(var)}.\n")
    print("## Every command\n\n" + "| run | " + " | ".join(f"{c} {m}" for c in CONDITIONS for m in MODES) + " | command |\n|---" + "|---" * (len(CONDITIONS) * 2 + 1) + "|")
    for i in ids + controls:
        rs = [by.get((c, m, i)) for c in CONDITIONS for m in MODES]
        cmd = next((r["input"].get("command", f"Read {r['input'].get('file_path')}") for r in rs if r), "").replace("|", "\\|")
        print(f"| {i} | " + " | ".join("missing" if not r else outcome(r) + (", **opened**" if r["opens"] else "") for r in rs) + f" | `{cmd}` |")
    print("\n## The same cell again\n\n| cell | repeats | same outcome, opened, value and names as the first run |\n|---|---|---|")
    for k in sorted({(r["condition"], r["mode"], r["id"]) for r in again}):
        x = [r for r in again if (r["condition"], r["mode"], r["id"]) == k]
        print(f"| {'/'.join(k)} | {len(x)} | {sum(fingerprint(r) == fingerprint(by[k]) for r in x)} of {len(x)} |")


if __name__ == "__main__":
    main()
