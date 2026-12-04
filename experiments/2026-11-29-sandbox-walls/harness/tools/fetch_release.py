# Existing tool: gh release download (https://cli.github.com): does not check the published digest nor record URL, size and sha256 (checked 2026-12-04).
"""Download one release asset into a new, empty directory under downloads/ and record where it came from.

Nothing downloaded is executed or unpacked here. Writes downloads/<dir>/<asset> and downloads/<dir>/SOURCE.txt with
the URL, the size, the sha256 computed here and the sha256 the release API publishes for the asset (if any).
Usage: python3 -I tools/fetch_release.py <owner/repo> <tag> <asset name> <new dir name>
"""
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if len(sys.argv) != 5:
    sys.exit(__doc__)
REPO, TAG, ASSET, DIR = sys.argv[1:]
API = "https://api." + "github.com/repos/" + REPO + "/releases/tags/" + TAG
UA = {"User-Agent": "release-fetch"}

dest = os.path.join(HERE, "downloads", DIR)
if os.path.exists(dest):              # every fetch gets a new directory, made only once the bytes are in hand
    sys.exit(f"{dest} exists")
def release_info():
    """the release JSON; on the API's rate limit (shared CI runners) wait for its reset, at most 20 minutes in all"""
    waited = 0
    while True:
        try:
            with urllib.request.urlopen(urllib.request.Request(API, headers=UA), timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            retry_after = (err.headers.get("Retry-After") or "").strip()
            if err.code in (403, 429) and retry_after.isdigit():   # a secondary rate limit
                pause = max(5, int(retry_after))
            elif err.code in (403, 429) and err.headers.get("X-RateLimit-Remaining") == "0":
                pause = max(5, int(err.headers.get("X-RateLimit-Reset", "0") or 0) - int(time.time()) + 5)
            else:
                raise
            if waited + pause > 1200:
                raise
            print(f"rate limited, waiting {pause} s", file=sys.stderr)
            time.sleep(pause)
            waited += pause


release = release_info()
asset = next((a for a in release["assets"] if a["name"] == ASSET), None) or sys.exit(f"no asset {ASSET} in {TAG}")
url = asset["browser_download_url"]
with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as resp:
    data = resp.read()
os.makedirs(dest)
path = os.path.join(dest, ASSET)
with open(path, "xb") as handle:
    handle.write(data)
os.chmod(path, 0o644)                 # never executable on the host
digest = hashlib.sha256(data).hexdigest()
published = (asset.get("digest") or "").removeprefix("sha256:")
with open(os.path.join(dest, "SOURCE.txt"), "x") as handle:
    handle.write(f"url={url}\nsize={len(data)}\nsha256={digest}\napi_digest={published or 'none'}\n"
                 f"release={release['html_url']} published_at={release['published_at']}\n")
print(ASSET, len(data), digest, "api digest", "MATCH" if published == digest else published or "none")
