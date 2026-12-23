# Existing tool: gh repo clone (https://cli.github.com/manual/gh_repo_clone): takes whole repositories, and 18,000 files are all that is needed.
"""Fetches the listed files with GraphQL, 40 at a time. Keeps the raw text only here (raw/), never in the lab's repository."""
import json, os, subprocess, sys, time   # noqa: E401
ENV = {k: v for k, v in os.environ.items() if k != "GH_TOKEN"}
rows = [l.rstrip("\n").split("\t") for l in open("list.tsv")]
done = {(r["repo"], r["path"], r["sha"]) for r in map(json.loads, open("raw/files.jsonl"))} if os.path.exists("raw/files.jsonl") else set()
rows = [r for r in rows if tuple(r) not in done]
print("to fetch", len(rows), flush=True)
with open("raw/files.jsonl", "a") as out:
    for i in range(0, len(rows), 40):
        part = rows[i:i + 40]
        q = "query{" + " ".join(f'r{n}:repository(owner:{json.dumps(a.split("/")[0])},name:{json.dumps(a.split("/")[1])}){{stargazerCount pushedAt isFork isArchived isTemplate '
                                f'object(oid:"{s}"){{... on Blob{{text isTruncated}}}}}}' for n, (a, p, s) in enumerate(part)) + "}"
        for attempt in range(6):
            p = subprocess.run(["gh", "api", "graphql", "-f", f"query={q}"], env=ENV, capture_output=True, text=True)
            try:
                data = json.loads(p.stdout)["data"]
                break
            except Exception:
                print("wait", p.stderr.strip()[:120], flush=True); time.sleep(15 * (attempt + 1))   # noqa: E702
        else:
            sys.exit("too many errors")
        for n, (a, path, s) in enumerate(part):
            r = data.get(f"r{n}")
            if r and r.get("object") and r["object"].get("text") is not None:
                out.write(json.dumps({"repo": a, "path": path, "sha": s, "stars": r["stargazerCount"], "pushed": r["pushedAt"], "fork": r["isFork"], "archived": r["isArchived"],
                                      "template": r["isTemplate"], "text": r["object"]["text"]}) + "\n")
        out.flush()
        time.sleep(0.6)
print("done", flush=True)
