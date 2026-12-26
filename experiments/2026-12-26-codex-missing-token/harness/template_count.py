# Existing tool: GitHub's code search (https://github.com/search): it finds the files; whether the key stands on one line or on many only reading them says
"""Added after the result: public `.env.example` files with a private key's first line: is the key on many lines? Needs `gh` with a login. Prints counts only, no names.
GitHub chooses which files it returns, at most 200 a question here, so each run gives slightly other files. On 26 December 2026: 394 files, 45 many, 261 one, 78 only in a
comment, 3 other, 2 without the line, 5 not loaded; two runs before it gave 46 many."""
import collections
import concurrent.futures
import json
import re
import subprocess
import time
import urllib.parse
import urllib.request


def found(question, page):
    r = subprocess.run(["gh", "api", "-X", "GET", "search/code", "-f", f"q={question}", "-f", "per_page=100", "-f", f"page={page}"], capture_output=True, text=True)
    return json.loads(r.stdout).get("items", []) if r.returncode == 0 else []


def text_of(url):
    try:
        return urllib.request.urlopen(urllib.parse.quote(url, safe=":/%"), timeout=15).read(300_000).decode("utf-8", "replace")
    except OSError:
        return None


def kind(text):
    if text is None:
        return "not loaded"
    lines, seen = text.replace("\r", "").split("\n"), set()
    for i, line in enumerate(lines):
        if not re.search(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY", line):
            continue
        if line.lstrip().startswith(("#", "//", ";")):
            seen.add("comment")
        elif not re.match(r"\s*(?:export )?[\w.]+\s*[=:]", line):
            seen.add("other")
        else:
            seen.add("many" if "-----END" not in line and any("-----END" in x for x in lines[i + 1:i + 80]) else "one")
    return next((k for k in ("many", "one", "comment", "other") if k in seen), "no such line")


def main():
    files = {}
    for first in ("BEGIN PRIVATE" + " KEY", "BEGIN RSA PRIVATE" + " KEY"):
        for page in (1, 2):
            for item in found(f'"{first}" filename:.env.example', page):
                files.setdefault(item["repository"]["full_name"], item["html_url"].replace("github.com", "raw.githubusercontent.com").replace("/blob/", "/"))
            time.sleep(7)
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        print(len(files), dict(collections.Counter(pool.map(lambda u: kind(text_of(u)), files.values()))))


if __name__ == "__main__":
    main()
