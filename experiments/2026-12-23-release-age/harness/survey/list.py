# Existing tool: none found (searched GitHub and the web for a count of projects whose npm ignores min-release-age, 2026-12-23)
"""Lists public .npmrc files that mention min-release-age (GitHub code search, sliced by file size). Resumable. Stores only repository, path and blob id."""
import json, os, subprocess, sys, time  # noqa: E401
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "data")
Q = "min-release-age filename:.npmrc"
TERMS = ["7", "3", "1", "2", "ignore-scripts", "save-exact", "audit", "engine-strict", "fund", "registry"]
last = [0.0]


def ask(q, page):
    for attempt in range(30):
        time.sleep(max(0, 7.5 - (time.time() - last[0])))
        last[0] = time.time()
        p = subprocess.run(["gh", "api", "-X", "GET", "search/code", "-f", f"q={q}", "-f", "per_page=100", "-f", f"page={page}"], capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout)
        msg = p.stderr.strip()[:100]
        print("wait", msg, flush=True)
        time.sleep(65 if ("403" in msg or "429" in msg or "rate" in msg.lower()) else 20)
    sys.exit("too many errors")


done = {}
if os.path.exists(f"{D}/slices.jsonl"):
    for line in open(f"{D}/slices.jsonl"):
        s = json.loads(line)
        done[s["q"]] = s


def record(q, total, rows, incomplete, note=""):
    s = {"q": q, "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "total": total, "got": len(rows), "incomplete": incomplete, "note": note, "rows": rows}
    with open(f"{D}/slices.jsonl", "a") as f:
        f.write(json.dumps(s) + "\n")
    done[q] = s
    print(f"{s['date']} {q[len(Q):]!r}: total {total}, got {len(rows)}, incomplete {incomplete} {note}", flush=True)


def take(lo, hi, extra="", terms=TERMS):
    q = f"{Q} size:{lo}..{hi}{extra}"
    if q in done:
        if done[q]["note"] != "split":
            return
        r = {"total_count": done[q]["total"]}
    else:
        r = ask(q, 1)
    total = r["total_count"]
    if total > 950 and (hi > lo or terms):
        if q not in done:
            record(q, total, [], r.get("incomplete_results"), "split")
        if hi > lo:
            mid = (lo + hi) // 2
            take(lo, mid, extra, terms)
            take(mid + 1, hi, extra, terms)
        else:
            take(lo, hi, f"{extra} {terms[0]}", terms[1:])
            take(lo, hi, f"{extra} NOT {terms[0]}", terms[1:])
        return
    rows, page, inc = [], 1, False
    while True:
        rows += [[i["repository"]["full_name"], i["path"], i["sha"]] for i in r["items"]]
        inc = inc or r.get("incomplete_results")
        if not r["items"] or page >= 10 or len(rows) >= total:
            break
        page += 1
        r = ask(q, page)
    record(q, total, rows, inc, "over 1000, truncated" if total > 1000 else "")


print("start", time.strftime("%F %T"), "unsliced estimate:", ask(Q, 1)["total_count"], flush=True)
edges = [0, 18, 19, 20, 22, 25, 30, 35, 40, 45, 50, 60, 70, 80, 100, 120, 150, 200, 300, 500, 1000, 3000, 400000]
for a, b in zip(edges, edges[1:]):
    take(a + (a > 0), b)
rows = sorted({tuple(x) for s in done.values() for x in s["rows"]})
with open(f"{D}/list.tsv", "w") as f:
    f.writelines("\t".join(x) + "\n" for x in rows)
print("done files", len(rows), "repos", len({x[0] for x in rows}), flush=True)
