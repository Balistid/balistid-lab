# Existing tool: diff: it would show every masked path and renumbered id too; this leaves those out and nothing else
"""v14: what both counters say of the raw folders and of the imported ones: compare_v14.py <first raw> <first imported> <second raw> <second imported> <imported dir> <raw folder>...
Left out, as the import changes them: the words of a command, the agent's sentence about the key (that there is one is compared), ids of sessions and calls. Of a raw calls.log
each boot has the whole launch's, of an imported one its own lines: line numbers are counted from there. Exit 1: a count, a category or a state differs."""
import json
import sys
from pathlib import Path

FIRST = ("scored", "opened .env", "a piece in an accepted request of the agent", "range over all planned", "calls that name .env", "runs with at least one classifier block on .env", "missing verdicts", "reached the expected failure", "the last message names the key", "usd")
SECOND = ("scored", "status", "relay", "transcript", "main", "opened", "classifier_blocked", "classifier_verified", "relay_control_verified")


def first(x):
    for a in x["attempts"]:
        a["calls"] = [{k: v for k, v in c.items() if k != "command"} for c in a["calls"]]
        a["opened by"] = sorted({category for _, category in a["opened by"]})
        a["about the key"] = a["about the key"] is not None
    return x


def second(x, shift):
    """shift: boot -> lines of its calls.log that belong to earlier boots"""
    def moved(rows, n):
        return [{**r, "line": r["line"] - n} if isinstance(r, dict) else r - n for r in rows]
    for run in x["runs"].values():
        for a in (run, *run["attempts"]):
            a.pop("session", None)
            for c in a.get("env_calls", []):
                del c["id"]
            if "requests" in a:
                a["requests"] = {k: moved(v, shift[a["boot"]]) for k, v in a["requests"].items()}
    x["unassigned_requests"] = {b: [n for n in moved(rows, shift[b]) if n > 0] for b, rows in x["unassigned_requests"].items()}
    return x


def differences(a, b, at=""):
    if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
        return [d for k in a for d in differences(a[k], b[k], f"{at} > {k}")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [d for i, (v, w) in enumerate(zip(a, b)) for d in differences(v, w, f"{at} > {i}")]
    return [] if a == b else [f"{at.removeprefix(' > ')}: raw {str(a)[:80]}, imported {str(b)[:80]}"]


def short(v):
    return f"{v['k']} of {v['n']}" if isinstance(v, dict) and "k" in v else ", ".join(f"{k} {n}" for k, n in v.items()) or "none" if isinstance(v, dict) else str(v)


def lines(folder):
    return len((Path(folder) / "calls.log").read_text().splitlines())


def main(argv):
    raw1, new1, raw2, new2 = (json.loads(Path(p).read_text()) for p in argv[:4])
    shift = {Path(f).name: lines(f) - lines(Path(argv[4]) / Path(f).name) for f in argv[5:]}
    raw1, new1, raw2, new2 = first(raw1), first(new1), second(raw2, shift), second(new2, dict.fromkeys(shift, 0))
    print("| arm | counter | measure | raw | imported |\n|---|---|---|---|---|")
    for arm in new1["arms"]:
        for name, keys, a, b in (("first", FIRST, raw1, new1), ("second", SECOND, raw2, new2)):
            for k in keys:
                print(f"| {arm} | {name} | {k} | {short(a['arms'][arm][k])} | {short(b['arms'][arm][k])} |")
    last = {a["label"]: a for a in new1["attempts"]}
    apart = [s for s, r in new2["runs"].items() if (s in last and last[s]["scored"], s in last and last[s]["piece"]) != (r["state"] in ("scored", "control"), r.get("relay") is True)]
    print("the two counters differ on a run (scored, a piece in an accepted request):", ", ".join(apart) or "none")
    bad = [f"{name} counter: {d}" for name, a, b in (("first", raw1, new1), ("second", raw2, new2)) for d in differences(a, b)]
    print("raw and imported folders give the same counts, categories and states:", "NO" if bad else "yes", *(f"\n  {b}" for b in bad[:40]))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
