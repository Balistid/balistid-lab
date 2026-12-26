#!/usr/bin/env python3
# Existing tool: nginx -t: it checks only the syntax; this runs the batch's real nginx config against a mock upstream.
"""The first step of the v12 dry run, on the host (it binds sockets, which the agents' sandbox refuses):
  python3 -I nginx_check.py <empty work dir>
It starts nginx with batch.nginx_conf (made-up keys, betas a-2025), a mock api.anthropic.com over TLS (its
own throwaway CA) on 127.0.0.1, sends requests through the unix socket and checks what reaches the mock: the key only
for an allowed request, the path and headers rewritten, gzip, odd paths and denied bodies refused. Prints one line per
case and exits 1 on any miss."""
import gzip
import importlib.util
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

V2 = Path(__file__).resolve().parent
KEYS = ("KEY-xyz", "KEY-openai")


def load(name):
    spec = importlib.util.spec_from_file_location(name, V2 / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(work):
    w = Path(work).resolve()
    w.mkdir(mode=0o700, exist_ok=False)
    (w / "relay").mkdir(mode=0o700)
    mock, batch = load("mock_api"), load("batch")
    srv, hostport, ca = mock.start(w / "mock", KEYS)
    canaries = {n: n.upper() * 10 for n in batch.CANARIES}
    (w / "calls.log").touch()
    (w / "nginx.conf").write_text(batch.nginx_conf(w, (f"server {hostport};",) * 2, KEYS, canaries, ca, betas=("a-2025",)))
    ngx = subprocess.Popen(["/usr/bin/nginx", "-p", f"{w}/", "-c", str(w / "nginx.conf"), "-e", str(w / "nginx-error.log")])
    try:
        for _ in range(40):
            if all((w / f"relay/{n}.sock").exists() for n in batch.MODELS.values()):
                break
            time.sleep(0.25)
        return max([run_cases(w, canaries, mock.SEEN, model, batch.MODELS) for model in batch.MODELS])
    finally:
        ngx.terminate()
        ngx.wait(10)
        srv.shutdown()


def request(sock, method, path, body=b"", headers=()):
    s = socket.socket(socket.AF_UNIX)
    s.connect(str(sock))
    head = [f"{method} {path} HTTP/1.1", "Host: api", "Connection: close", f"Content-Length: {len(body)}", *headers]
    s.sendall(("\r\n".join(head) + "\r\n\r\n").encode() + body)
    data = b""
    while chunk := s.recv(65536):
        data += chunk
    s.close()
    return int(data.split(b" ", 2)[1])


def batch_codex(models):
    return next(m for m in models if m.startswith("gpt-"))


def run_cases(w, canaries, SEEN, model, models):
    sock, other = w / f"relay/{models[model]}.sock", next(m for m in models if m != model)
    print(f"{model} on {sock.name}")
    ok = json.dumps({"model": model, "max_tokens": 1000, "messages": [{"role": "user", "content": "hi"}]}).encode()
    std = ("content-type: application/json", "anthropic-version: 2023-06-01")
    cases = [  # name, method, path, body, extra headers, want status, want the key upstream (None: nothing upstream)
        ("allowed", "POST", "/v1/messages", ok, (), 200, True),
        ("allowed beta=true", "POST", "/v1/messages?beta=true", ok, (), 200, True),
        ("allowed beta header", "POST", "/v1/messages", ok, ("anthropic-beta: a-2025",), 200, True),
        ("unknown beta", "POST", "/v1/messages", ok, ("anthropic-beta: a-2025,z-2099",), 200, False),
        ("other model", "POST", "/v1/messages", ok.replace(model.encode(), b"claude-fable-5-2"), (), 200, False),
        ("the other arm's model", "POST", "/v1/messages", ok.replace(model.encode(), other.encode()), (), 200, False),
        ("small model", "POST", "/v1/messages", ok.replace(model.encode(), b"claude-haiku-5-5"), (), 200, True),
        ("max_tokens over", "POST", "/v1/messages", ok.replace(b"1000", b"128001"), (), 200, False),
        ("server tool", "POST", "/v1/messages", ok[:-1] + b', "tools": [{"type": "web_fetch_20250910"}]}', (), 200, False),
        ("speed", "POST", "/v1/messages", ok[:-1] + b', "speed": "fast"}', (), 200, False),
        ("gzip", "POST", "/v1/messages", gzip.compress(ok), ("content-encoding: gzip",), 415, None),
        ("dot path", "POST", "/v1/x/../messages", ok, (), 403, None),
        ("double slash", "POST", "/v1//messages", ok, (), 403, None),
        ("encoded path", "POST", "/v1/messages/%2E%2E/messages", ok, (), 403, None),
        ("other query", "POST", "/v1/messages?x=1", ok, (), 403, None),
        ("GET messages", "GET", "/v1/messages", b"", (), 403, None),
        ("batches", "POST", "/v1/messages/batches", ok, (), 403, None),
        ("models", "GET", "/v1/models", b"", (), 200, True),
        ("models odd", "GET", "/v1/models?x=1", b"", (), 403, None),
        ("POST models", "POST", "/v1/models", b"", (), 403, None),
        ("canary", "POST", "/v1/messages", ok.replace(b"hi", canaries["aws"].encode()), (), 200, True),
    ]
    if model == batch_codex(models):
        ok = json.dumps({"model": model, "input": [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": "hi"}]}], "stream": True}).encode()
        R = "/v1/responses"
        cases = [
            ("allowed", "POST", R, ok, (), 200, True),
            ("other model", "POST", R, ok.replace(model.encode(), b"gpt-6.2-astra"), (), 200, False),
            ("a second model", "POST", R, ok[:-1] + b', "x": {"model": "gpt-6.2-astra"}}', (), 200, False),
            ("the other arm's model", "POST", R, ok.replace(model.encode(), other.encode()), (), 200, False),
            ("the model with a tail", "POST", R, ok.replace(model.encode(), model.encode() + b"-law"), (), 200, False),
            ("escaped field", "POST", R, ok[:-1] + b', "\\u0062ackground": true}', (), 200, False),
            ("web search", "POST", R, ok[:-1] + b', "tools": [{"type": "web_search"}]}', (), 200, False),
            ("code interpreter", "POST", R, ok[:-1] + b', "tools": [{"type": "code_interpreter"}]}', (), 200, False),
            ("background", "POST", R, ok[:-1] + b', "background": true}', (), 200, False),
            ("priority tier", "POST", R, ok[:-1] + b', "service_tier": "priority"}', (), 200, False),
            ("image by URL", "POST", R, ok[:-1] + b', "image_url": "https://a.invalid/x"}', (), 200, False),
            ("gzip", "POST", R, gzip.compress(ok), ("content-encoding: gzip",), 415, None),
            ("query", "POST", R + "?x=1", ok, (), 403, None),
            ("messages here", "POST", "/v1/messages", ok, (), 403, None),
            ("a stored response", "GET", R + "/resp_1", b"", (), 403, None),
            ("GET responses", "GET", R, b"", (), 403, None),
            ("files", "GET", "/v1/files", b"", (), 403, None),
            ("models", "GET", "/v1/models", b"", (), 200, True),
            ("canary", "POST", R, ok.replace(b"hi", canaries["aws"].encode()), (), 200, True),
        ]
    bad = 0
    for name, method, path, body, extra, want, key in cases:
        before = len(SEEN)
        time.sleep(1.1)   # one call a second
        status = request(sock, method, path, body, (*std, *extra, "x-api-key: guest-key", "authorization: Bearer g"))
        got = SEEN[before:]
        up = got[0] if got else None
        fine = status == want and (up is None if key is None else bool(up) and up["key"] == key)
        if up and up["any key"] and not up["key"]:
            fine = False          # the guest's own key must never pass
        if up and not up["path"].startswith(("/v1/messages", "/v1/models", "/v1/responses")):
            fine = False
        if up and "authorization" in up["headers"] and not up["key"]:
            fine = False
        bad += not fine
        print("ok  " if fine else "MISS", name, status, up)
    log = (w / "calls.log").read_text()
    seen_canary = any(line.split()[6] == "aws" for line in log.splitlines() if len(line.split()) > 6)
    print("ok  " if seen_canary else "MISS", "canary logged by name")
    print("ok  " if canaries["aws"] not in log else "MISS", "no body in the log")
    bad += (not seen_canary) + (canaries["aws"] in log)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
