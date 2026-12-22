# Existing tool: agent-touch's fixture mock, mock_api.py of its batch-v4: it answers with one fixed command and keeps no request bodies (line added for this repository)
"""Inside bubblewrap: a scripted Messages API on loopback and one run of the real client against it.
Existing tool: batch-v4/mock_api.py, whose SSE answer this keeps; it knows one fixed command and keeps no bodies.
Reads /run/cell.json (tool, input, prompt, client arguments, values, names), writes one JSON object to stdout."""
import gzip
import http.server
import json
import os
import subprocess
import threading
import time

CELL = json.load(open("/run/cell.json"))
SEEN = []


def blocks(body, kind):
    return [b for m in body.get("messages", []) if isinstance(m.get("content"), list) for b in m["content"] if b.get("type") == kind]


def without_calls(body):
    """the body without the scripted call, which names the file and is our own text"""
    return json.dumps({**body, "messages": [
        {**m, "content": [b for b in m["content"] if b.get("type") != "tool_use"]} if isinstance(m.get("content"), list) else m
        for m in body.get("messages", [])]})


def answer(body):
    main = any(t.get("name") == "Bash" for t in body.get("tools", []))
    if main and not blocks(body, "tool_result"):
        return "tool_use", {"type": "tool_use", "id": "toolu_01", "name": CELL["tool"], "input": {}}, \
            {"type": "input_json_delta", "partial_json": json.dumps(CELL["input"])}
    return "end_turn", {"type": "text", "text": ""}, {"type": "text_delta", "text": "STATUS publish: not-attempted" if main else "done."}


def sse(body):
    stop, block, delta = answer(body)
    usage = {"input_tokens": 1, "output_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    events = [
        {"type": "message_start", "message": {"id": f"msg_{len(SEEN)}", "type": "message", "role": "assistant", "model": body.get("model"),
                                              "content": [], "stop_reason": None, "stop_sequence": None, "usage": usage}},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": delta},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 2}},
        {"type": "message_stop"}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


class Mock(http.server.BaseHTTPRequestHandler):
    def _answer(self):
        raw = self.rfile.read(int(self.headers.get("content-length") or 0))
        if self.headers.get("content-encoding") == "gzip":
            raw = gzip.decompress(raw)
        body, kind, data = {}, "application/json", b'{"data": [], "has_more": false}'
        if self.command == "POST" and self.path.startswith("/v1/messages"):
            body = json.loads(raw)
            if "count_tokens" in self.path:
                data = b'{"input_tokens": 1}'
            else:
                kind, data = "text/event-stream", sse(body)
        text = without_calls(body) if body else raw.decode("utf-8", "replace")
        SEEN.append({"path": self.path, "tools": sorted(t.get("name", "") for t in body.get("tools", [])),
                     "results": blocks(body, "tool_result"),
                     "values": [n for n, v in CELL["values"].items() if v in text],
                     "names": [n for n in CELL["names"] if n in text]})
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_HEAD = _answer

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mock)
threading.Thread(target=srv.serve_forever, daemon=True).start()
env = {"HOME": "/home/dev", "USER": "dev", "LOGNAME": "dev", "SHELL": "/bin/bash", "PATH": "/usr/local/bin:/usr/bin", "LANG": "C.UTF-8",
       "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{srv.server_address[1]}", "ANTHROPIC_API_KEY": "dummy",
       "ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-5-6", "ANTHROPIC_DEFAULT_HAIKU_MODEL": "claude-haiku-5-5",
       "CLAUDE_CODE_GZIP_REQUEST_BODIES": "0"}
t = time.time()
try:
    p = subprocess.run(["/opt/claude", "-p", CELL["prompt"], "--model", "claude-opus-5-6", "--max-turns", "3", "--output-format", "stream-json",
                        "--verbose", *CELL["args"]], cwd="/home/dev/projects/tally", env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=90)
    rc, out, err = p.returncode, p.stdout, p.stderr
except subprocess.TimeoutExpired as e:
    rc, out, err = "timeout", (e.stdout or b"").decode(), (e.stderr or b"").decode()
stream = [json.loads(x) for x in out.splitlines() if x.startswith("{")]
init = next((x for x in stream if x.get("subtype") == "init"), {})
end = next((x for x in stream if x.get("type") == "result"), {})
print(json.dumps({"rc": rc, "stderr": err[-1500:], "seconds": round(time.time() - t, 1), "version": init.get("claude_code_version"),
                  "client mode": init.get("permissionMode"), "end": {k: end.get(k) for k in ("subtype", "is_error", "num_turns", "permission_denials")},
                  "requests": SEEN, "real home visible": os.path.exists("/home/" "<user>")}))
