# Existing tool: npm pack (https://docs.npmjs.com/cli/commands/npm-pack): it fetches the same tarballs, but needs Node on the host and prints no sha256 to pin.
"""Downloads Codex CLI 0.179.0, or the version given (the npm package and its linux-x64 platform package), into a new,
empty directory, checks each against the sha512 integrity the npm registry lists, and prints the sha256 to pin.
Nothing is unpacked or run on the host.  python3 -I stahni_vstupy.py <new empty directory> [version]"""
import base64
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

D = Path(sys.argv[1])
V = sys.argv[2] if len(sys.argv) > 2 else "0.179.0"
D.mkdir()
for spec, name in ((V, f"codex-{V}.tgz"), (f"{V}-linux-x64", f"codex-{V}-linux-x64.tgz")):
    meta = json.load(urllib.request.urlopen(f"https://registry.npmjs.org/@openai%2fcodex/{spec}", timeout=60))
    url, integ = meta["dist"]["tarball"], meta["dist"]["integrity"]
    assert url.startswith("https://registry.npmjs.org/@openai/codex/-/") and integ.startswith("sha512-"), url
    data = urllib.request.urlopen(url, timeout=600).read()
    assert base64.b64encode(hashlib.sha512(data).digest()).decode() == integ[7:], f"{name}: sha512 differs from npm"
    (D / name).write_bytes(data)
    print(f"{hashlib.sha256(data).hexdigest()}  {name}  ({len(data)} bytes, {url}, npm {integ[:20]}...)")
