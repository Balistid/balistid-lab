"""Save one file of a public repository at a tag (through the read-only contents API) under docs/, for quoting.

Usage: python3 -I tools/fetch_doc.py <owner/repo> <tag> <path in repo> <output name>
       python3 -I tools/fetch_doc.py <owner/repo> <tag> <dir in repo>/ -     (list a directory)
"""
import json
import os
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO, TAG, PATH, OUT = sys.argv[1:5]
url = ("https://api." + "github.com/repos/" + REPO + "/contents/" + urllib.parse.quote(PATH.rstrip("/"))
       + "?ref=" + TAG)
raw = not PATH.endswith("/")
headers = {"User-Agent": "doc-fetch", "Accept": "application/vnd." + "github.raw" if raw else "application/json"}
with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as resp:
    data = resp.read()
if not raw:
    for entry in json.loads(data):
        print(entry["type"], entry["size"], entry["path"])
    sys.exit(0)
dest = os.path.join(HERE, "docs", OUT)
with open(dest, "xb") as handle:
    handle.write(data)
print(dest, len(data), "bytes from", REPO, TAG, PATH)
