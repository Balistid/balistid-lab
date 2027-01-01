# Existing tool: survey/ in this folder (https://github.com/Balistid/balistid-lab/tree/main/experiments/2026-12-23-release-age/harness) counts npm; this one counts the pnpm that projects pin
"""Which pnpm do public projects pin that set minimumReleaseAge? pnpm_pins.py RAW.json [PAGES] > ../results/pnpm-pins.tsv

Only reads GitHub, through `gh`. GitHub shows at most 1,000 results a search, so the search runs once for each of three file sizes. RAW.json holds the names and stays on your computer; the table has none. If RAW.json exists already, only the table is made."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

SIZES = ("<400", "400..1200", ">1200")
NAME = "pnpm-workspace.yaml"


def gh(*args):
    for _ in range(5):
        r = subprocess.run(["gh", "api", *args], capture_output=True, text=True)
        try:
            return json.loads(r.stdout)
        except ValueError:
            time.sleep(20)
    sys.exit("GitHub did not answer: " + r.stderr[:200])


def search(pages):
    found = set()
    for size in SIZES:
        for page in range(1, pages + 1):
            got = gh("-X", "GET", "search/code", "-f", f"q=minimumReleaseAge filename:{NAME} size:{size}", "-f", "per_page=100", "-f", f"page={page}")["items"]
            found |= {(x["repository"]["full_name"], x["path"]) for x in got}
            time.sleep(6.5)
            if len(got) < 100:
                break
    return sorted(found)


def read(batch):
    text = "{... on Blob{text}}"
    parts = []
    for i, (repo, path) in enumerate(batch):
        owner, name = repo.split("/")
        parts.append(f"r{i}:repository(owner:{json.dumps(owner)},name:{json.dumps(name)}){{stargazerCount isFork w:object(expression:{json.dumps('HEAD:' + path)}){text} j:object(expression:{json.dumps('HEAD:' + path[:-len(NAME)] + 'package.json')}){text}}}")
    data = gh("graphql", "-f", "query={" + " ".join(parts) + "}").get("data") or {}
    for i, (repo, path) in enumerate(batch):
        v = data.get(f"r{i}")
        if not v:
            continue
        age = re.search(r"^minimumReleaseAge:\s*[\"']?(\d+)", (v["w"] or {}).get("text") or "", re.M)
        try:
            pin = json.loads((v["j"] or {}).get("text") or "{}").get("packageManager")
        except (ValueError, AttributeError):
            pin = None
        yield {"repo": repo, "path": path, "stars": v["stargazerCount"], "fork": v["isFork"], "age": int(age[1]) if age else None, "pm": pin}


def table(rows):
    """One project per owner, the one with the most stars; no forks; the setting is there and above 0."""
    owners = {}
    for x in sorted(rows, key=lambda x: (-(x.get("stars") or 0), x["repo"], x["path"])):
        if x.get("age") and not x["fork"]:
            owners.setdefault(x["repo"].split("/")[0].lower(), x)
    pins = []
    for x in owners.values():
        m = re.match(r"pnpm@v?(\d+\.\d+\.\d+)", x["pm"] or "")
        pins.append(m[1] if m else "not pinned")
    return {p: pins.count(p) for p in pins}


def main():
    raw = Path(sys.argv[1])
    if not raw.exists():
        found = search(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
        raw.write_text(json.dumps([x for i in range(0, len(found), 40) for x in read(found[i:i + 40])]))
    counts = table(json.loads(raw.read_text()))
    print("pnpm\towners")
    for p in sorted(counts, key=lambda p: [int(n) for n in p.split(".")] if p[0].isdigit() else [999]):
        print(f"{p}\t{counts[p]}")


if __name__ == "__main__":
    main()
