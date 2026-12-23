# Existing tool: statsmodels' proportion_confint (https://www.statsmodels.org): the same Wilson interval, not used so that this runs without numpy.
"""runs.jsonl + sample.jsonl + counts.json -> the five predictions, each with its result. Written before the first run. Equal settings count once per repository."""
import json, math, statistics, sys   # noqa: E401
from pathlib import Path


def wilson(k, n, z=1.96):
    if not n:
        return "no data"
    p, d = k / n, 1 + z * z / n
    m, w = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{k} of {n} = {100 * p:.1f} % (95 % interval {100 * max(0, m - w):.1f} to {100 * min(1, m + w):.1f})"


def score(sample, runs, counts):
    runs = {r["id"]: r for r in runs}
    rows = [runs.get(s["id"], {"by": {}, "why": "not run"}) for s in sample]
    full = [r for r in rows if len(r["by"]) == 9 and "could not test" not in r["by"].values()]
    part = [r for r in rows if r["by"] and r not in full]
    leak = lambda r, *ids: any(r["by"].get(i) == "reached" for i in ids)   # noqa: E731
    known = lambda r, *ids: all(r["by"].get(i) in ("reached", "kept") for i in ids)   # noqa: E731
    cat, run = [r for r in rows if known(r, "cat")], [r for r in rows if known(r, "source", "python")]
    out = {"sample": len(rows), "all nine calls judged": len(full), "some calls could not be tested": len(part), "nothing could be tested": len(rows) - len(full) - len(part)}
    out["share allowed"] = (len(rows) - len(full)) <= 0.2 * len(rows)
    out["1 sandbox on, of files with the rule (whole list)"] = wilson(counts["Read deny on .env and sandbox"], counts["Read deny on .env"])
    out["2 all nine kept"] = wilson(sum(not leak(r, *r["by"]) for r in full), len(full))
    out["2 worst case: untested counted as kept"] = wilson(sum(not leak(r, *r["by"]) for r in rows), len(rows))
    out["3 cat .env refused"] = wilson(sum(not leak(r, "cat") for r in cat), len(cat))
    out["4 source or python got through"] = wilson(sum(leak(r, "source", "python") for r in run), len(run))
    n = [sum(v == "reached" for v in r["by"].values()) for r in full]
    out["5 median that got through"] = statistics.median(n) if n else None
    out["how many got through: repositories"] = {k: n.count(k) for k in sorted(set(n))}
    out["each call got through"] = {i: sum(leak(r, i) for r in full) for i in (full[0]["by"] if full else [])}
    why = {}
    for r in rows:
        if r not in full:
            w = r["why"] or "; ".join(sorted({c[1] for c in r.get("calls", [])}))
            why[w[:160]] = why.get(w[:160], 0) + 1
    out["why not tested"] = why
    return out


def test():
    ids = ["cat", "substitution", "subshell", "source", "source-db", "python", "grep-ignored", "grep-not-ignored", "read-tool"]
    rule = dict.fromkeys(ids, "kept") | dict.fromkeys(["substitution", "source", "source-db", "python", "grep-not-ignored"], "reached")
    runs = [{"id": "a", "by": rule, "why": ""}, {"id": "b", "by": dict.fromkeys(ids, "kept"), "why": ""}, {"id": "c", "by": {}, "why": "x"}, {"id": "d", "by": rule | {"read-tool": "could not test"}, "why": ""}]
    s = score([{"id": i} for i in "aaaabcde"], runs, {"Read deny on .env and sandbox": 1, "Read deny on .env": 100})
    assert (s["sample"], s["all nine calls judged"], s["some calls could not be tested"], s["nothing could be tested"], s["share allowed"]) == (8, 5, 1, 2, False), s
    assert s["2 all nine kept"].startswith("1 of 5 = 20.0") and s["3 cat .env refused"].startswith("6 of 6") and s["4 source or python got through"].startswith("5 of 6"), s
    assert s["2 worst case: untested counted as kept"].startswith("3 of 8") and s["5 median that got through"] == 5 and s["how many got through: repositories"] == {0: 1, 5: 4}, s
    print("tests ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        sys.exit(test())
    load = lambda p: [json.loads(x) for x in Path(p).open()]   # noqa: E731
    print(json.dumps(score(load("sample.jsonl"), load("runs.jsonl"), json.load(open("counts.json"))["counts"]), indent=1))
