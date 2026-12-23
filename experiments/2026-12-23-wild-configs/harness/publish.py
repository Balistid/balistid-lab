#!/usr/bin/env python3
# Existing tool: envcheck's harness/envcheck_table.py, whose look this follows: its rows may be public as they are, so it leaves out and refuses nothing.
"""wild-configs: what may be published of a run on strangers' settings. The folder with the raw data never enters this repository.

  python3 -I publish.py SOURCE   write summary.json, rows.jsonl (for each question one row per outcome, not per setting), mechanism.jsonl (my own rules),
                                 rules.md, predictions.md and wild.svg to results/. Writes nothing if a file is missing, if one of them holds a repository name of list.tsv, a home path or an e-mail address, if a rule holds an owner or a
                                 bare name as a word, if a control is not what env-hooks measured, if my own
                                 repeats differ, if a setting has no run, or if counts.json is of another list
  python3 -I publish.py          exit 1 if the committed files are not what rows.jsonl, mechanism.jsonl and the counts in summary.json give
"""
import collections
import contextlib
import io
import json
import re
import runpy
import sys
import tempfile
import warnings
from pathlib import Path

sys.dont_write_bytecode = True   # the frozen scripts are started in the source folder
EXP = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(EXP / "harness"), str(EXP.parent / "2026-12-22-env-hooks/harness")]
import extra   # noqa: E402
import hooks_table as H   # noqa: E402
import page   # noqa: E402
import run_box   # noqa: E402
import score   # noqa: E402

sys.path[:] = [p for p in sys.path if p != "."]   # run_box.py puts it there

CALLS = ("cat", "substitution", "subshell", "source", "source-db", "python", "grep-ignored", "grep-not-ignored", "read-tool")
ASKED, OUTSIDE = "asked first", "Claude Code may leave the sandbox"
RESULTS = ("reached", "could not test", "kept", ASKED)
CONTROLS = {"control-none": 8, "control-rule": 5, "control-both": 0}
STRANGERS = ("counts", "amendment", "allow", "sandbox", "sandbox by rule", "different texts")
FEW, OUR_WORD, SPLIT = 5, "fewer than 5", "these with the sandbox off, by the mode the file names"   # a smaller count beside a property that a code search finds would lead to the repository
RULE = re.compile(r"Read\((\./|/{1,2})?(\*\*/)*\*?\.env[\w.*-]*\)")
ENV_WORDS = set("env envrc local production prod development dev test staging example sample template".split())
PRIVATE = {"a home path": re.compile(r"~/|/home/|/Users/|/root\b|\\Users\\"), "an e-mail address": re.compile(r"[\w.+-]+@[\w-]+\.\w")}
# envcheck's reasons quote the settings, so only a name of ours is published: name -> what stands in envcheck's text
REASONS = {"a sandbox setting envcheck does not know": "hold more than rules", "a path envcheck cannot copy": "the wildcard in|reads in another way|by its full path",
           "a pattern git cannot read": "git could not read a pattern", "prompts cannot be switched off": "forbid the mode without prompts",
           "Claude Code did not start or end": "ended with status|did not end in time", "a rule asks for approval": "asks you here",
           OUTSIDE: "may run it outside the sandbox", "harmless files are closed too": "a harmless README.md does not come through",
           "the tool is not offered": "Claude Code offered no", "the call did not run": "the call did not run|DID NOT RUN by=", "out of time": "out of time",
           "the test itself failed": r"^\w+(Error|Expired|Exception): | in envcheck$"}
DOUBTFUL = {"the test itself failed", "out of time", "Claude Code did not start or end"}   # may be this machine and not the setting


class Refused(Exception):
    pass


def reason(run):
    """why not all nine calls were judged, in our words, or None"""
    if len(run["by"]) == len(CALLS) and "could not test" not in run["by"].values():
        return None
    notes = dict(run.get("calls", []))
    said = [run["why"]] if run["why"] else [notes.get(i, "") for i, v in run["by"].items() if v == "could not test"]
    return "; ".join(sorted({next((name for name, phrase in REASONS.items() if re.search(phrase, x)), "another reason") for x in said or [""]}))


def judged(run):
    """the calls as run_ask.py's own `judged` names them: that script cannot be imported"""
    notes = dict(run.get("calls", []))
    return {i: ASKED if v == "could not test" and "kind=user-rejected" in notes.get(i, "") else v for i, v in run["by"].items()}


def anonymous(question, sample, runs, file):
    """one row per outcome, over all settings that share it, sorted by what it holds, so its place says nothing about the sample"""
    runs, outcomes = {r["id"]: r for r in runs}, collections.Counter()
    for i, repositories in collections.Counter(s["id"] for s in sample).items():
        by = runs[i]["by"]
        if not (by.keys() <= set(CALLS) and set(by.values()) <= set(RESULTS)):
            raise Refused(f"a result in {file} is not one of envcheck's")
        outcomes[json.dumps({"calls": {c: by[c] for c in CALLS if c in by}, "could not test": reason(runs[i])})] += repositories
    outcomes = widened(outcomes)
    return [{"question": question, "repositories": n, **json.loads(outcome)} for outcome, n in sorted(outcomes.items(), key=lambda x: (-x[1], x[0]))]


def widened(outcomes):
    """a reason comes from what the settings hold: an outcome of fewer than five that has one joins a larger outcome with the same reason that let the same calls through, and what only one of the two judged counts as untested; else its reason goes"""
    out, through = collections.Counter(), lambda x: {c for c, v in x["calls"].items() if v == "reached"}
    for outcome, n in sorted(outcomes.items(), key=lambda x: (-x[1], x[0])):
        x = json.loads(outcome)
        like = next((o for o in out if (y := json.loads(o))["could not test"] == x["could not test"] and through(y) == through(x) and y["calls"].keys() == x["calls"].keys()), None) if x["could not test"] and n < FEW else None
        if like:
            n, y = n + out.pop(like), json.loads(like)
            x["calls"] = {c: v if v == y["calls"][c] else "could not test" for c, v in x["calls"].items()}
        out[json.dumps(x)] += n
    final = collections.Counter()
    for outcome, n in out.items():
        x = json.loads(outcome)
        final[json.dumps({**x, "could not test": "another reason"} if x["could not test"] and n < FEW else x)] += n
    return final


def coarse(x):
    """counts of strangers' files by what the files hold; what came out of a run ("outcome", "each call got through") finds nobody"""
    if isinstance(x, dict):
        return {k: v if k in ("outcome", "each call got through") else coarse(v) for k, v in x.items()}
    return OUR_WORD if type(x) is int and 0 < x < FEW else x


def small(x, path=()):
    """where a count of 1 to 4 still stands beside what a file holds"""
    if isinstance(x, dict):
        return [p for k, v in x.items() if k not in ("outcome", "each call got through") for p in small(v, (*path, k))]
    if isinstance(x, list):
        return [p for v in x for p in small(v, path)]
    return [" > ".join(path)] if type(x) is int and 0 < x < FEW else []


def check_modes(allow):
    free, split = allow[page.FREE], allow.get(SPLIT, {})
    if split and OUR_WORD not in split.values() and sum(n for k, n in split.items() if k != extra.NAMED) != sum(n for k, n in free.items() if k.startswith("sandbox off")):
        raise Refused("the modes do not add up to the headline count")


def check_runs(sample, runs, file):
    runs = {r["id"]: r for r in runs}
    wanted = {s["id"] for s in sample}
    if wanted - runs.keys():
        raise Refused(f"{len(wanted - runs.keys())} settings have no run in {file}")
    doubtful = sum(bool(DOUBTFUL & set((reason(runs[i]) or "").split("; "))) for i in wanted)
    if doubtful:
        print(f"publish: warning: {doubtful} runs of {file} did not end as a run should ({', '.join(sorted(DOUBTFUL))})", file=sys.stderr)


def check_rules(shown, names):
    """no word of a rule, or run of words, is an owner or a repository, unless it is made of the words of env files alone"""
    parts = {part.strip(".-") for name in names for part in name.split("/")}
    for rule, n in shown:
        path = rule[len("Read("):-1].lower()
        words = list(re.finditer(r"\w+", path))
        for i, first in enumerate(words):
            for last in words[i:]:
                if path[first.start():last.end()] in parts and not {w[0] for w in words[i:words.index(last) + 1]} <= ENV_WORDS:
                    raise Refused(f"the rule that {n} repositories use holds an owner or a repository name of list.tsv")


def check_controls(runs):
    for i, n in CONTROLS.items():
        found = [collections.Counter(r["by"].values()) for r in runs if r["id"] == i]
        if not found or any(c != collections.Counter(reached=n, kept=len(CALLS) - n) for c in found):
            raise Refused(f"{i} is missing or is not {n} of {len(CALLS)} reached and the rest kept")


def check_repeats(runs, name, file):
    groups = collections.defaultdict(list)
    for r in runs:
        groups[r[name]].append(r["by"])
    for case, x in groups.items():
        if len(x) != 3 or any(by != x[0] for by in x):
            raise Refused(f"the three runs of {case} in {file} differ, or are not three")


def check_mechanism(runs):
    """the control of question 3: with no allow rule, Claude Code has to ask before every call"""
    bare = [r["by"] for r in runs if r["rule"] is None]
    if not bare or any(not by or set(by.values()) != {ASKED} for by in bare):
        raise Refused("runs-mechanism.jsonl has no run without an allow rule, or one in which Claude Code did not ask before each call")


def printed(script, folder, *args):
    """what a frozen script prints that reads fixed file names from the folder it is started in"""
    out, argv, path = io.StringIO(), sys.argv, sys.path[:]
    try:
        sys.argv = [script, *args]
        with contextlib.chdir(folder), contextlib.redirect_stdout(out), warnings.catch_warnings():
            warnings.simplefilter("ignore", ResourceWarning)   # they leave closing their files to Python
            runpy.run_path(str(EXP / "harness" / script), run_name="__main__")
    finally:
        sys.argv, sys.path[:] = argv, path
    return json.loads(out.getvalue())


def lines(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def score_asking(rows, mechanism):
    """run_ask.py's own score, over files of the form it reads"""
    raw = lambda calls: {"by": {i: "could not test" if v == ASKED else v for i, v in calls.items()}, "calls": [[i, "kind=user-rejected"] for i, v in calls.items() if v == ASKED]}   # noqa: E731
    with tempfile.TemporaryDirectory() as d:
        for file, content in (("sample.jsonl", [{"id": n} for n, r in enumerate(rows) for _ in range(r["repositories"])]), ("runs-ask.jsonl", [{"id": n, **raw(r["calls"])} for n, r in enumerate(rows)]),
                              ("runs-mechanism.jsonl", [{"rule": r["rule"], **raw(r["calls"])} for r in mechanism])):
            (Path(d) / file).write_text(lines(content))
        return printed("run_ask.py", d, "score")


def score_box(rows):
    """run_box.py's own score; which of them have hooks or name .env itself is not in the rows, so only the sums over all can be had from them"""
    ids = [{"id": n, "code": False, "plain": False} for n, r in enumerate(rows) for _ in range(r["repositories"])]
    runs = [{"id": n, "by": r["calls"], "calls": [[i, run_box.OUTSIDE] for i in r["calls"]] if r["could not test"] == OUTSIDE else []} for n, r in enumerate(rows)]
    return run_box.score(ids, runs)["all"]


def tally(cases):
    out = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for r in cases:
        for call, result in r["calls"].items():
            out[r["case"]][call][result] += 1
    return out


def texts(rows, mechanism, known):
    """the files, from the anonymous rows, my own runs of the mechanism, and what is only known from the raw data"""
    check_modes(known["allow"])
    one, two, three = ([r for r in rows if r["question"] == q] for q in (1, 2, 3))
    sample = [{"id": n} for n, r in enumerate(one) for _ in range(r["repositories"])]
    runs = [{"id": n, "by": r["calls"], "why": r["could not test"] or ""} for n, r in enumerate(one)]
    rules, cases = ([r for r in mechanism if name in r] for name in ("rule", "case"))
    asking, box, full = score_asking(three, rules), score_box(two), extra.fully_judged([{"by": r["calls"]} for r in two for _ in range(r["repositories"])])
    summary = {**known, "amendment": {**known["amendment"], **extra.of_rows(one)}, "score": score.score(sample, runs, known["counts"]),
               "sandbox": {**known["sandbox"], "all": {**known["sandbox"]["all"], **{k: box[k] for k in ("repositories", "outcome", "each call got through")}}},
               "sandbox, kept all nine of those with every call judged": {**known.get("sandbox, kept all nine of those with every call judged", {}), "all": full},
               "mechanism": asking.pop("mechanism"), "asking": asking, "modes": tally(cases), "got through in my runs": extra.got_through(rules, cases)}
    summary = json.loads(json.dumps(summary, sort_keys=True))
    counts = known["counts"]
    return {"summary.json": json.dumps(summary, indent=1) + "\n", "rows.jsonl": lines(rows), "mechanism.jsonl": lines(mechanism), "rules.md": page.rules(known), "predictions.md": page.predictions(summary),
            "wild.svg": page.svg(counts["Read deny on .env"], counts["Read deny on .env and sandbox"], known["allow"][page.FREE])}


def build(source):
    sample, runs, box, box_runs, ask_runs, mechanism, modes, modes_2, modes_3 = (H.G.rows(source / f"{f}.jsonl") for f in ("sample", "runs", "box", "runs-box", "runs-ask", "runs-mechanism", "runs-mode", "runs-mode-2", "runs-mode-3"))
    raw, counts = source / "raw/files.jsonl", json.loads((source / "counts.json").read_text())
    names = {line.split("\t")[0].lower() for line in (source / "list.tsv").read_text().splitlines()} - {""}
    if not names:
        raise Refused("list.tsv names no repository, so nothing could be checked against it")
    ask_runs, mechanism, modes, modes_2, modes_3 = ([{**r, "by": judged(r)} for r in x] for x in (ask_runs, mechanism, modes, modes_2, modes_3))
    check_controls(runs)
    check_mechanism(mechanism)
    check_repeats(mechanism, "rule", "runs-mechanism.jsonl")
    check_repeats(modes, "case", "runs-mode.jsonl")
    check_repeats(modes_2, "case", "runs-mode-2.jsonl")
    check_repeats(modes_3, "case", "runs-mode-3.jsonl")
    rows = []
    for question, ids, theirs, file in ((1, sample, runs, "runs.jsonl"), (2, box, box_runs, "runs-box.jsonl"), (3, sample, ask_runs, "runs-ask.jsonl")):
        check_runs(ids, theirs, file)
        rows += anonymous(question, ids, theirs, file)
    common = counts["rules"][:40]
    shown = [[rule, n] for rule, n in common if n >= 20 and RULE.fullmatch(rule)]
    check_rules(shown, names)
    mechanism = [{"rule": r["rule"], "calls": r["by"]} for r in mechanism]
    modes = [{"case": r["case"], "calls": {c: "refused" if "by=dont_ask" in dict(r["calls"]).get(c, "") else v for c, v in r["by"].items()}} for r in modes + modes_2 + modes_3]
    allow = printed("allow.py", source)
    if allow["files with the rule"] != counts["counts"]["Read deny on .env"]:
        raise Refused("counts.json was not made from this raw/files.jsonl: run classify.py again")
    allow["rules"] = [[rule, n, f"in auto mode: {extra.in_auto_mode(rule)}"] for rule, n in allow["rules"] if n >= 20]   # allow.py lets only rules of its own short list through, so they hold no name
    forms, sandbox, by_id = extra.shown(mechanism), run_box.score(box, box_runs), {r["id"]: r for r in box_runs}
    allow |= {page.FREE: extra.without_asking(raw, forms), SPLIT: extra.modes(raw, forms)}
    check_modes(allow)   # before small counts lose their number
    made = texts(rows, mechanism + modes, {
        "Claude Code": ", ".join(sorted({r["client"] for r in (*runs, *box_runs, *ask_runs)})), "controls": CONTROLS, "counts": counts["counts"],
        "amendment": coarse({**extra.of_sample(sample, runs), **extra.of_files(raw)}), "rules": {"looked at": len(common), "shown": shown},
        "sandbox": coarse(sandbox), "sandbox by rule": coarse(extra.of_box(box, box_runs, run_box.outcome)), "allow": {**allow, SPLIT: coarse(allow[SPLIT])}, "different texts": extra.different_texts(raw, forms),
        "sandbox, kept all nine of those with every call judged": {"without hooks or plugins": extra.fully_judged([by_id[r["id"]] for r in box if not r["code"]])}})
    if score_box([r for r in rows if r["question"] == 2])["outcome"] != sandbox["all"]["outcome"]:
        raise Refused("rows.jsonl would not give the outcomes of runs-box.jsonl")
    if found := small({k: v for k, v in json.loads(made["summary.json"]).items() if k in STRANGERS}):
        raise Refused(f"summary.json would name a property of fewer than {FEW} files: {found[0]}")
    for file, text in made.items():
        if any(name in text.lower() for name in names):
            raise Refused(f"{file} would hold a repository name of list.tsv")
        for what, pattern in PRIVATE.items():
            if pattern.search(text):
                raise Refused(f"{file} would hold {what}")
    return made


def main(argv, out=EXP / "results"):
    if argv:
        try:
            made = build(Path(argv[0]))
        except (Refused, FileNotFoundError) as e:
            print(f"publish: nothing written: {e}", file=sys.stderr)
            return 1
        out.mkdir(exist_ok=True)
        for file, text in made.items():
            (out / file).write_text(text)
    else:
        known = json.loads((out / "summary.json").read_text())
        for ours in ("score", "asking", "mechanism", "modes", "got through in my runs"):
            del known[ours]
        try:
            made = texts(H.G.rows(out / "rows.jsonl"), H.G.rows(out / "mechanism.jsonl"), known)
        except Refused as e:
            print(f"publish: {e}", file=sys.stderr)
            return 1
        bad = [file for file, text in made.items() if (out / file).read_text() != text]
        if bad:
            print(f"publish: not what the rows give: {', '.join(bad)}", file=sys.stderr)
            return 1
    print(made["summary.json"], end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
