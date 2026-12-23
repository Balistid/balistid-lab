# Existing tool: gh search code (https://cli.github.com/manual/gh_search_code): at most 1000 results a query, so this asks again for each range of sizes.
"""Lists public .claude/settings.json files that mention .env, by GitHub's code search, in slices by size (a query gives at most 1000)."""
import json, os, subprocess, sys, time   # noqa: E401
Q = 'path:.claude filename:settings.json ".env"'
ENV = {k: v for k, v in os.environ.items() if k != "GH_TOKEN"}
seen, last = {}, 0.0


def ask(q, page, n=100):
    global last
    for attempt in range(8):
        time.sleep(max(0, 6.6 - (time.time() - last))); last = time.time()   # noqa: E702
        p = subprocess.run(["gh", "api", "-X", "GET", "search/code", "-f", f"q={q}", "-f", f"per_page={n}", "-f", f"page={page}"], env=ENV, capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout)
        print("wait:", p.stderr.strip()[:120], flush=True)
        time.sleep(30)
    raise SystemExit("too many errors")


def take(lo, hi):
    q = f"{Q} size:{lo}..{hi}"
    r = ask(q, 1)
    total = r["total_count"]
    if total > 950 and hi > lo:
        mid = (lo + hi) // 2
        take(lo, mid); take(mid + 1, hi)   # noqa: E702
        return
    page, got = 1, 0
    while True:
        for i in r["items"]:
            seen[(i["repository"]["full_name"], i["path"])] = i["sha"]
        got += len(r["items"])
        if not r["items"] or page >= 10 or got >= total:
            break
        page += 1
        r = ask(q, page)
    print(f"{time.strftime('%H:%M:%S')} size {lo}..{hi}: total {total}, got {got}, incomplete {r.get('incomplete_results')}, all {len(seen)}", flush=True)
    with open("list.tsv", "w") as f:
        f.writelines(f"{a}\t{b}\t{s}\n" for (a, b), s in sorted(seen.items()))


edges = [0, 200, 300, 400, 500, 600, 700, 800, 900, 1000, 1150, 1300, 1500, 1700, 2000, 2300, 2700, 3200, 4000, 5000, 7000, 10000, 20000, 400000]
for a, b in zip(edges, edges[1:]):
    take(a + (a > 0), b)
print("done", len(seen))
