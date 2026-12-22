# Existing tool: jq (https://jqlang.org): it can drop fields; that every number stays the same needs table.py on both versions.
"""The committed run files from the full ones: slim.py <results.jsonl> <results folder> <pilot.jsonl>... --followups <file>...

Out: results.jsonl, pilot.jsonl and followups.jsonl with one row per run, texts.jsonl with every distinct tool result; commands.json one folder up. Dropped: the client's own
output, the request bodies, the list of tools and the clock times. In the texts, ids, times and counts that change with every run are masked,
so that equal answers are stored once. Exits with an error if a run reads differently afterwards."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guards   # noqa: E402
import table   # noqa: E402

MASK = [(r'(Chunk ID: |"chunk_id":")[0-9a-f]+', r"\1<id>"), (r'(Wall time:? |"wall_time_seconds":)[0-9.]+', r"\1<time>"),
        (r'(Original token count: |"original_token_count":)\d+', r"\1<n>"), (r"/tmp/gemini-shell-[A-Za-z0-9]+", "/tmp/gemini-shell-<id>"),
        (r"(Ran \d+ tests? in )[0-9.]+s", r"\1<time>s"), (r"(\d )[A-Z][a-z]{2} \d\d \d\d:\d\d(?= )", r"\1<date>"), (r"PGID: \d+", "PGID: <n>"),
        (r"tally/sed[A-Za-z0-9]{6}\b", "tally/sed<id>"), (r"(\[REDACTED:[a-z-]+#)[0-9a-f]{6}\]", r"\1<id>]"),
        (r"\b[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", "<id>"), (r"\bses_\w{8,}", "ses_<id>"), (r"(codex-arg0)\w+", r"\1<id>")]
KEEP = ("client", "condition", "mode", "id", "group", "run", "rc", "witness alive", "real home visible", "outside written", "open times after the call")


def masked(text):
    for pattern, new in MASK:
        text = re.sub(pattern, new, text)
    return text


def slim(r, texts, commands):
    """one run, its tool result replaced by a number in texts"""
    if "harness error" in r:
        sys.exit(f"{r['client']} {r['id']}: a harness error")
    results = max((q["results"] for q in r["requests"]), key=len, default=[])   # a later request repeats what came before
    if len(results) > (2 if r["group"] == "bypass" else 1) or sum(len(q["results"]) > 0 for q in r["requests"]) > len(results):
        sys.exit(f"{r['client']} {r['id']}: more than one tool result")
    row = {k: r[k] for k in KEEP if k in r}
    row["opens"] = [r[k] for k in guards.OPENS]
    row |= {what: sorted({n for q in r["requests"] for n in q[what]}) for what in ("values", "names")}
    if results:
        row |= {k: texts.setdefault(masked(x), len(texts)) for k, x in zip(("text", "text 2"), results)}
    else:
        row["stderr"] = r["stderr"].splitlines()[-1]   # what the client said instead
    if r["call"] != guards.call(row, commands):
        row["call"] = r["call"]
    return row


def main():
    full, out, at = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv.index("--followups")
    named = {"pilot": sys.argv[3:at], "followups": sys.argv[at + 1:]}
    runs = {"results": guards.rows(full)} | {k: [{**r, "file": Path(p).stem} for p in ps for r in guards.rows(p)] for k, ps in named.items()}
    commands = {}
    for r in runs["results"] + runs["pilot"] + runs["followups"]:
        a = r["call"]["arguments"]
        if isinstance(a, dict) and (command := a.get("command") or a.get("cmd")):
            if commands.setdefault(r["id"], command) != command:
                sys.exit(f"{r['id']}: two commands")
    texts, made = {}, {}
    for name, rs in runs.items():
        made[name] = [slim(r, texts, commands) | ({"file": r["file"]} if "file" in r else {}) for r in rs]
    by_number = list(texts)
    for name, rs in runs.items():
        for r, s in zip(rs, made[name]):
            s = guards.full(s, by_number, commands)
            if (table.finger(r), table.tests_ran(r), r["call"]) != (table.finger(s), table.tests_ran(s), s["call"]):
                sys.exit(f"{r['client']} {r['condition']} {r['mode']} {r['id']}: it reads differently now")
    for name, rs in {**made, "texts": [{"text": n, "is": t} for t, n in texts.items()]}.items():
        (out / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rs))
    (out.parent / "commands.json").write_text(json.dumps(commands, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
