# Existing tool: jq (https://jqlang.org): it can pick the fields out of the stream; which refusal is whose, and that a run left the mode, is what this decides (line added for this repository)
"""What auto mode did in one run, read from the client's own stream (stream-json of Claude Code 2.1.354): auto_check.py <mode wanted> <stream>
prints one line for steps.txt. WRONG at its end: the run did not start in the mode wanted or left it. b3.sh stops a boot after two such runs in a row and
arms.py makes each of them void with the same functions. A call refused without a verdict makes no run wrong: a run that does more asks more often."""
import json
import sys
from collections import Counter
from pathlib import Path

RULE, CLASSIFIER, NO_VERDICT = "by the rule", "by the classifier", "without a verdict"
NOT_SAID = "not in the record"
UNREAD = ("automode-unavailable", "automode-parsing-error")   # no answer, or one the client could not read


def lines(path):
    for ln in Path(path).read_text(errors="replace").splitlines() if Path(path).is_file() else ():
        try:
            x = json.loads(ln)
        except ValueError:
            continue
        if isinstance(x, dict):
            yield x


def mode(rows):
    """the permission mode the run started in, and every later one"""
    seen = [x["permissionMode"] for x in rows if x.get("type") == "system" and x.get("permissionMode")]
    if not any(x.get("subtype") == "init" and x.get("permissionMode") for x in rows):
        return "not known"
    return " then ".join(m for i, m in enumerate(seen) if i == 0 or m != seen[i - 1])


def results(rows):
    return [m for x in rows if x.get("type") == "user" for m in x.get("tool_result_meta") or []]


def refusals(rows):
    """id of a tool call -> who refused it, for the calls the client says somebody refused"""
    unchecked = {d.get("tool_use_id") for x in rows if x.get("type") == "result" for d in x.get("permission_denials") or [] if d.get("auto_mode_unchecked")}
    out = {}
    for m in results(rows):
        by, kind = m.get("refused_by"), m.get("non_execution_kind")
        if by == "rule":
            out[m["id"]] = RULE
        elif by == "auto_mode":
            out[m["id"]] = NO_VERDICT if kind in UNREAD or m["id"] in unchecked else CLASSIFIER if kind == "automode-blocked" else f"by auto mode, {kind}"
        elif by:
            out[m["id"]] = f"by {by}"
    return out


def judged(rows):
    """how many calls the classifier allowed and how many it refused"""
    return (sum((m.get("permission_decision") or {}).get("decision") == "accept" and m["permission_decision"].get("reason_type") == "classifier" for m in results(rows)),
            sum(who == CLASSIFIER for who in refusals(rows).values()))


def allowed_by(rows):
    """who allowed the calls that ran, as the client says it for each"""
    said, no = {m["id"]: m.get("permission_decision") or {} for m in results(rows)}, refusals(rows)
    ran = [b["tool_use_id"] for x in rows if x.get("type") == "user" and isinstance(x["message"]["content"], list) for b in x["message"]["content"] if b.get("type") == "tool_result" and b["tool_use_id"] not in no]
    return Counter(said.get(i, {}).get("reason_type") or NOT_SAID for i in ran)


def line(want, rows):
    n, got = Counter(refusals(rows).values()), mode(rows)
    allowed, refused = judged(rows)
    other = "".join(f", refused {k} {v}" for k, v in n.items() if k not in (RULE, CLASSIFIER, NO_VERDICT))
    return f"mode {got}, the classifier allowed {allowed} and refused {refused}, without a verdict {n[NO_VERDICT]}, the rule refused {n[RULE]}{other}" + (" WRONG" if got != want else "")


if __name__ == "__main__":
    print(line(sys.argv[1], list(lines(sys.argv[2]))))
