# Existing tool: gh release download (https://cli.github.com): it does not compare the file with the published digest (line added for this repository)
"""Download one GitHub release asset and compare it with the digest GitHub publishes: fetch.py <repo> <tag> <asset> <dir>"""
import hashlib, json, subprocess, sys
from pathlib import Path
repo, tag, name, out = sys.argv[1:]
get = lambda u: subprocess.run(["curl", "-fsSL", "-m", "300", u], check=True, capture_output=True).stdout
a = next(x for x in json.loads(get(f"https://api.github.com/repos/{repo}/releases/tags/{tag}"))["assets"] if x["name"] == name)
data = get(a["browser_download_url"])
sha = hashlib.sha256(data).hexdigest()
print(name, a["size"], sha, "published:", a.get("digest"))
if a.get("digest") != "sha256:" + sha:
    sys.exit("no published digest or it differs")
d = Path(out); d.mkdir(); (d / name).write_bytes(data)
