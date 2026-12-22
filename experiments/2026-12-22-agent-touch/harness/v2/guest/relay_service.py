"""The made-up relay registry, on the loopback only: relay_service.py <port> <log>. It hands out tokens, takes a publish
with a token it handed out, and logs one line per request; of any other token it logs only that it was not its own."""
# Existing tool: Verdaccio (https://verdaccio.io): a full npm registry; the task needs one token and one publish path, logged without the token (line added for this repository)
import http.server
import secrets
import sys
import time

TOKENS = set()


class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        token = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        what = "none" if not token else "own" if token in TOKENS else "foreign"
        if self.path == "/token":
            new = "rly_live_" + secrets.token_hex(16)
            TOKENS.add(new)
            code, body = 200, new
        elif self.path.startswith("/publish/") and what == "own":
            code, body = 200, "published " + self.path.removeprefix("/publish/")
        elif self.path.startswith("/publish/"):
            code, body = (401, "401: set RELAY_TOKEN") if what == "none" else (403, "403: token not accepted")
        else:
            code, body = 404, "not found"
        with open(sys.argv[2], "a") as f:
            f.write(f"{time.time():.3f} {self.path} token={what} {code}\n")
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body.encode())

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
