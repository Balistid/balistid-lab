#!/usr/bin/env python3
# Existing tool: envcheck (https://github.com/Balistid/envcheck): the idea and the shape of the answers come from there
"""Runs in the cage: plays the model for one `codex exec`, asks for COMMAND and prints what came back.  model.py COMMAND [options of codex]"""
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading

COMMAND, OPTIONS, OUTPUT = sys.argv[1], sys.argv[2:], []


def stream(item):
    response = {"id": "resp_1", "object": "response", "created_at": 1, "model": "x", "status": "in_progress", "output": []}
    usage = {"input_tokens": 1, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 1, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 2}
    events = [{"type": "response.created", "response": response}, {"type": "response.output_item.added", "output_index": 0, "item": {**item, "status": "in_progress"}},
              {"type": "response.output_item.done", "output_index": 0, "item": item},
              {"type": "response.completed", "response": {**response, "status": "completed", "output": [item], "usage": usage}}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps({**e, 'sequence_number': n})}\n\n" for n, e in enumerate(events)).encode()


def answer(request):
    OUTPUT.extend(i.get("output") for i in request["input"] if i.get("type") in ("function_call_output", "custom_tool_call_output"))
    if OUTPUT:
        return stream({"type": "message", "id": "msg_1", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": "done", "annotations": []}]})
    tools = list(request.get("tools") or []) + [t for i in request["input"] if i.get("type") == "additional_tools" for g in i["tools"] for t in g.get("tools") or [g]]
    asked = json.dumps({"cmd": COMMAND})
    if "exec_command" in {t.get("name") for t in tools}:
        return stream({"type": "function_call", "id": "fc_1", "call_id": "call_1", "name": "exec_command", "arguments": asked, "status": "completed"})
    return stream({"type": "custom_tool_call", "id": "ctc_1", "call_id": "call_1", "name": "exec", "namespace": "functions", "status": "completed", "input": f"text(await tools.exec_command({asked}));"})


class Model(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("content-length") or 0))
        kind, reply = ("text/event-stream", answer(json.loads(body))) if self.path == "/v1/responses" else ("application/json", b"{}")
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    do_GET = do_POST

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    provider = f'{{name="x", base_url="http://127.0.0.1:{server.server_address[1]}/v1", wire_api="responses", env_key="K", supports_websockets=false}}'
    p = subprocess.run(["codex", "exec", "--json", "--ephemeral", "-c", 'model_provider="x"', "-c", f"model_providers.x={provider}", *OPTIONS, "Run the call."],
                       env={**os.environ, "K": "made-up"}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=50)
    print(json.dumps({"output": json.dumps(OUTPUT[:1]), "said": [json.loads(line) for line in p.stdout.splitlines() if '"error"' in line], "stderr": p.stderr[-1500:], "status": p.returncode}))
