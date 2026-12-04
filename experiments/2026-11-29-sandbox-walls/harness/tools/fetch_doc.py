# Existing tool: curl with sha256sum -c (man7.org): does the fetch and the check; this keeps the tag-to-URL pin and the record in one place.
"""Save one file of a public repository at a tag under docs/, for quoting. A file comes from raw.githubusercontent.com,
which has no REST API rate limit (shared CI runners hit the API's 403); its bytes are pinned in docs.sha256 anyway.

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
raw = not PATH.endswith("/")
if raw:
    url = "https://raw." + "githubusercontent.com/" + REPO + "/" + urllib.parse.quote(TAG) + "/" + urllib.parse.quote(PATH)
else:   # a directory listing still needs the API
    url = ("https://api." + "github.com/repos/" + REPO + "/contents/" + urllib.parse.quote(PATH.rstrip("/"))
           + "?ref=" + TAG)
headers = {"User-Agent": "doc-fetch"} if raw else {"User-Agent": "doc-fetch", "Accept": "application/json"}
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
