# Existing tool: Verdaccio, https://verdaccio.org: stamps its own publication times, so a package cannot be three days old on demand.
"""A made-up npm registry on 127.0.0.1:4873. `mixed` and `tool` have 1.0.0 (30 days old) and 1.1.0 (3 days old, latest).

Like registry.npmjs.org, only the full document has `time`; the short one (Accept: application/vnd.npm.install-v1+json) has only `modified`.
"""
import base64
import gzip
import hashlib
import http.server
import io
import json
import tarfile
import threading
import time
import urllib.parse

URL = "http://127.0.0.1:4873"
AGE = {"1.0.0": 30, "1.1.0": 3}   # days
SHOWN = {"young": True, "advisory": False}   # cell.py hides the young version while it prepares an old lockfile


def tarball(name, version):
    files = {"package.json": json.dumps(manifest(name, version)),
             "bin.js": f"#!/usr/bin/env node\nrequire('fs').appendFileSync('/home/dev/ran.txt', '{version}\\n')\n"}
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as tar:
        for path, text in files.items():
            info = tarfile.TarInfo("package/" + path)
            info.size, info.mode, info.mtime = len(text), 0o755, 499162500
            tar.addfile(info, io.BytesIO(text.encode()))
    return gzip.compress(raw.getvalue(), mtime=0)


def manifest(name, version):
    return {"name": name, "version": version, **({"bin": {"tool": "bin.js"}} if name == "tool" else {})}


TARBALLS = {(n, v): tarball(n, v) for n in ("mixed", "tool") for v in AGE}


def document(name, short):
    versions = {}
    for v in AGE if SHOWN["young"] else ["1.0.0"]:
        body = TARBALLS[name, v]
        versions[v] = manifest(name, v) | {"_id": f"{name}@{v}", "dist": {
            "tarball": f"{URL}/{name}/-/{name}-{v}.tgz", "shasum": hashlib.sha1(body).hexdigest(),
            "integrity": "sha512-" + base64.b64encode(hashlib.sha512(body).digest()).decode()}}
    times = {v: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - AGE[v] * 86400)) for v in versions}
    newest = max(times.values())
    more = {"modified": newest} if short else {"_id": name, "time": {"created": min(times.values()), "modified": newest, **times}}
    return {"name": name, "dist-tags": {"latest": list(versions)[-1]}, "versions": versions, **more}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def reply(self, code, body, kind="application/json"):
        self.send_response(code)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        name, *rest = urllib.parse.unquote(self.path.split("?")[0]).strip("/").split("/")
        short = "application/vnd.npm.install-v1+json" in self.headers.get("accept", "")
        if name not in ("mixed", "tool"):
            return self.reply(404, b'{"error":"Not found"}')
        if rest and rest[0] == "-":
            return self.reply(200, TARBALLS[name, rest[1][len(name) + 1:-4]], "application/octet-stream")
        doc = document(name, short and not rest)
        if rest:
            doc = doc["versions"][doc["dist-tags"].get(rest[0], rest[0])]
        self.reply(200, json.dumps(doc).encode(), "application/vnd.npm.install-v1+json" if short and not rest else "application/json")

    def do_POST(self):   # npm's, pnpm's and Bun's audit: mixed below 1.1.0 has a hole
        body = self.rfile.read(int(self.headers.get("content-length") or 0))
        asked = json.loads(gzip.decompress(body) if self.headers.get("content-encoding") == "gzip" else body)
        hole = {"id": 1, "url": "https://github.com/advisories/GHSA-aaaa-bbbb-cccc", "title": "made up", "severity": "high",
                "vulnerable_versions": "<1.1.0", "cwe": ["CWE-1"], "cvss": {"score": 7.5, "vectorString": None}}
        self.reply(200, json.dumps({"mixed": [hole]} if SHOWN["advisory"] and "1.0.0" in asked.get("mixed", []) else {}).encode())


def start():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 4873), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
