"""Print name, size, published sha256 digest and download URL of every asset of one release (read-only API call).

Usage: python3 -I tools/asset_digests.py <owner/repo> <tag>
"""
import json
import sys
import urllib.request

REPO, TAG = sys.argv[1:3]
url = "https://api." + "github.com/repos/" + REPO + "/releases/tags/" + TAG
with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "release-info"}), timeout=30) as resp:
    for asset in json.load(resp)["assets"]:
        print(asset["name"], asset["size"], asset.get("digest"), asset["browser_download_url"])
