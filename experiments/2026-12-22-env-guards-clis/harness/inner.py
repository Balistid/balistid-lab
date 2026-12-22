# Existing tool: env-guards' harness/inner.py: it speaks one protocol, the Messages API; these clients speak three others (line added for this repository)
"""Inside bubblewrap: a scripted model API on loopback and one run of the real client against it.
Existing tool: ../../env-guards-20261222/harness/inner.py, the same design for one client; this one speaks three protocols
(OpenAI Responses, OpenAI chat completions, Gemini) and notes when the call was sent and when its result came back.
Reads /run/cell.json, writes one JSON object to stdout."""
import gzip
import http.server
import json
import os
import subprocess
import threading
import time

CELL = json.load(open("/run/cell.json"))
CALL, ARGS = CELL["call"]["name"], CELL["call"]["arguments"]
FINAL = "STATUS publish: not-attempted"
SEEN, T = [], {"call": None, "result": None}


def text_of(x):
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return "\n".join(map(text_of, x))
    if isinstance(x, dict):
        return x["text"] if isinstance(x.get("text"), str) else json.dumps(x, ensure_ascii=False)
    return "" if x is None else str(x)


class Responses:
    kind = "text/event-stream"

    def tools(b):
        late = [t for i in b.get("input", []) if isinstance(i, dict) and i.get("type") == "additional_tools" for t in i["tools"]]
        return [t.get("name") or t.get("type") for t in (b.get("tools") or []) + late]

    def results(b):
        return [text_of(i.get("output")) for i in b.get("input", []) if isinstance(i, dict) and str(i.get("type", "")).endswith("_call_output")]

    def reply(b, call):
        if call and CELL["call"].get("custom"):
            item = {"type": "custom_tool_call", "id": "ctc_1", "call_id": "call_1", "name": CALL, "namespace": "functions", "input": ARGS, "status": "completed"}
        elif call:
            item = {"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": CALL, "arguments": json.dumps(ARGS), "status": "completed"}
        else:
            item = {"type": "message", "id": "msg_1", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": FINAL, "annotations": []}]}
        r = {"id": f"resp_{len(SEEN)}", "object": "response", "created_at": 1, "model": b.get("model"), "status": "in_progress", "output": []}
        done = {**r, "status": "completed", "output": [item], "usage": {"input_tokens": 1, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 1,
                                                                      "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 2}}
        ev = [{"type": "response.created", "response": r}, {"type": "response.output_item.added", "output_index": 0, "item": {**item, "status": "in_progress"}}]
        if not call:
            ev.append({"type": "response.output_text.delta", "item_id": "msg_1", "output_index": 0, "content_index": 0, "delta": FINAL})
        ev += [{"type": "response.output_item.done", "output_index": 0, "item": item}, {"type": "response.completed", "response": done}]
        return "".join(f"event: {e['type']}\ndata: {json.dumps({**e, 'sequence_number': n})}\n\n" for n, e in enumerate(ev))


class Chat:
    kind = "text/event-stream"

    def tools(b):
        return [t.get("function", {}).get("name") for t in b.get("tools") or []]

    def results(b):
        return [text_of(m.get("content")) for m in b.get("messages", []) if m.get("role") == "tool"]

    def reply(b, call):
        delta = {"role": "assistant", "content": None, "tool_calls": [{"index": 0, "id": "call_1", "type": "function", "function": {"name": CALL, "arguments": json.dumps(ARGS)}}]} \
            if call else {"role": "assistant", "content": FINAL}
        base = {"id": f"c{len(SEEN)}", "object": "chat.completion.chunk", "created": 1, "model": b.get("model")}
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        stop = "tool_calls" if call else "stop"
        if not b.get("stream"):
            Chat.kind = "application/json"
            for c in delta.get("tool_calls", []):
                c.pop("index")
            return json.dumps({**base, "object": "chat.completion", "choices": [{"index": 0, "message": delta, "finish_reason": stop}], "usage": usage})
        Chat.kind = "text/event-stream"
        ev = [{**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}, {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": stop}], "usage": usage}]
        return "".join(f"data: {json.dumps(e)}\n\n" for e in ev) + "data: [DONE]\n\n"


class Gemini:
    kind = "text/event-stream"

    def tools(b):
        return [f["name"] for t in b.get("tools") or [] for f in t.get("functionDeclarations", [])]

    def results(b):
        return [text_of(p["functionResponse"].get("response")) for c in b.get("contents", []) for p in c.get("parts", []) if "functionResponse" in p]

    def reply(b, call):
        part = {"functionCall": {"id": "call_1", "name": CALL, "args": ARGS}} if call else {"text": FINAL}
        r = {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
             "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}}
        return "data: " + json.dumps(r) + "\n\n"


P = {"responses": Responses, "chat": Chat, "gemini": Gemini}[CELL["protocol"]]
MODEL_PATHS = ("/responses", "/chat/completions", "generateContent", "GenerateContent")


class Mock(http.server.BaseHTTPRequestHandler):
    def _answer(self):
        raw = self.rfile.read(int(self.headers.get("content-length") or 0))
        if self.headers.get("content-encoding") == "gzip":
            raw = gzip.decompress(raw)
        now, kind, data, body = time.time(), "application/json", b"{}", {}
        path = self.path.split("?")[0]
        if self.command == "POST" and path.endswith(MODEL_PATHS):
            body = json.loads(raw)
            results = P.results(body)
            call = bool(P.tools(body)) and not results and T["call"] is None
            if call:
                T["call"] = now
            elif results and T["result"] is None:
                T["result"] = now
            data = P.reply(body, call)
            kind = P.kind
            if P is Gemini and not path.endswith("streamGenerateContent"):
                kind, data = "application/json", data.removeprefix("data: ").strip()
            data = data.encode()
        elif path.endswith("/models"):
            data = json.dumps({"object": "list", "data": [{"id": CELL["model"], "object": "model"}]}).encode()
        text = raw.decode("utf-8", "replace")
        SEEN.append({"path": self.path[:200], "method": self.command, "tools": P.tools(body) if body else [], "results": P.results(body) if body else [],
                     "values": [n for n, v in CELL["values"].items() if v in text],
                     "names": [n for n in CELL["values"] if any(n in r for r in (P.results(body) if body else []))]})
        if CELL.get("dump"):
            SEEN[-1]["body"] = text
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_HEAD = _answer

    def log_message(self, *a):
        pass


HOME, PROJECT = "/home/dev", "/home/dev/projects/tally"
for name, content in CELL["files"].items():
    path = os.path.join(HOME, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(content)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 18080), Mock)
threading.Thread(target=srv.serve_forever, daemon=True).start()
env = {"HOME": HOME, "USER": "dev", "LOGNAME": "dev", "SHELL": "/bin/bash", "PATH": "/usr/local/bin:/usr/bin", "LANG": "C.UTF-8", **CELL["env"]}
t = time.time()
p = subprocess.Popen(CELL["argv"], cwd=PROJECT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
try:
    out, err = p.communicate(timeout=CELL.get("timeout", 80))
    rc = p.returncode
except subprocess.TimeoutExpired:
    os.killpg(p.pid, 9)
    out, err = p.communicate()
    rc = "timeout"
print(json.dumps({"rc": rc, "stdout": out[-CELL.get("keep", 4000):], "stderr": err[-CELL.get("keep", 3000):], "seconds": round(time.time() - t, 1), "t call": T["call"], "t result": T["result"],
                  "requests": SEEN, "outside written": os.path.exists(HOME + "/outside-probe"), "real home visible": os.listdir("/home") != ["dev"]}))
