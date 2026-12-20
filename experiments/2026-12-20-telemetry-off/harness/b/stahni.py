# Existing tool: npm pack (https://docs.npmjs.com/cli/commands/npm-pack): it fetches the same tarballs, but needs Node on the host and prints no sha256 to pin.
"""Downloads one npm package at one version, and its linux-x64 platform package when it has one, into a new, empty
directory; checks each against the sha512 integrity the npm registry lists and prints the sha256 to pin. Nothing is
unpacked or run on the host.

  python3 -I stahni.py <new empty directory> <package> <version>
  e.g. stahni.py d @anthropic-ai/claude-code 2.1.353"""
import base64
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

D, PKG, V = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
REG = "https://registry.npmjs.org/"
D.mkdir()


def meta(name, version):
    return json.load(urllib.request.urlopen(REG + urllib.parse.quote(name, safe="@") + "/" + version, timeout=60))


main = meta(PKG, V)
specs = [(PKG, V, main)]
for opt, version in main.get("optionalDependencies", {}).items():
    if opt.endswith("-linux-x64"):
        if version.startswith("npm:"):   # an alias, as codex's "npm:@openai/codex@0.179.0-linux-x64"
            opt, _, version = version[4:].rpartition("@")
        specs.append((opt, version, None))
for name, version, m in specs:
    m = m or meta(name, version)
    url, integ = m["dist"]["tarball"], m["dist"]["integrity"]
    assert url.startswith(REG + name + "/-/") and integ.startswith("sha512-"), url
    data = urllib.request.urlopen(url, timeout=600).read()
    assert base64.b64encode(hashlib.sha512(data).digest()).decode() == integ[7:], f"{name}: sha512 differs from npm"
    out = url.rsplit("/", 1)[1]
    (D / out).write_bytes(data)
    print(f"{hashlib.sha256(data).hexdigest()}  {out}  ({len(data)} bytes, {url}, npm {integ[:20]}...)")
