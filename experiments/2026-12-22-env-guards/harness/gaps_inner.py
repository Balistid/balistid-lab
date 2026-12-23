# Existing tool: inner.py beside it: it asks for one call and ends; this plays a list of calls in one session and acts between them.
"""Inside the cage of gaps.py, but outside Claude Code's own sandbox: plays the model for one session and writes down what came back.
Reads /out/plan.json, writes /out/result.json and /out/requests.txt."""
import fcntl
import gzip
import http.server
import json
import os
import pty
import re
import select
import signal
import socketserver
import struct
import subprocess
import termios
import threading
import time
from pathlib import Path

PLAN = json.loads(Path("/out/plan.json").read_text())
PROJECT, AWAY = Path("/home/dev/work/app"), Path("/home/dev/away")   # nothing in the sandbox may write to AWAY
STEPS, LOCK = PLAN["steps"], threading.Lock()
MOUNTS = os.readlink("/proc/self/ns/mnt")   # a command in the sandbox has other namespaces than this process
asked, answered, bodies = [], {}, []


def act(command):
    """what somebody outside the sandbox does while the session runs"""
    subprocess.run(["/bin/sh", "-c", command], cwd=PROJECT, check=False, capture_output=True)


def stream(model, block, delta, stop):
    message = {"id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant", "model": model, "content": [], "stop_reason": None, "stop_sequence": None,
               "usage": {"input_tokens": 1, "output_tokens": 1}}
    events = [{"type": "message_start", "message": message}, {"type": "content_block_start", "index": 0, "content_block": block},
              {"type": "content_block_delta", "index": 0, "delta": delta}, {"type": "content_block_stop", "index": 0},
              {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": {"output_tokens": 1}}, {"type": "message_stop"}]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def note(block):
    """one answer to one call, and whether the call left the sandbox"""
    i = int(block["tool_use_id"].split("_")[1])
    content = block["content"] if isinstance(block["content"], str) else "\n".join(x.get("text", "") for x in block["content"] or [])
    answered[i] = {"kind": STEPS[i]["kind"], "error": bool(block.get("is_error")), "said": content, "wrote outside": (AWAY / str(i)).exists(),
                   "same namespaces": MOUNTS in content, "seconds": round(time.time() - asked[i], 2)}


def play(request):
    bodies.append(json.dumps(request))
    done = stream(request.get("model"), {"type": "text", "text": ""}, {"type": "text_delta", "text": "done"}, "end_turn")
    if "Bash" not in [t.get("name") for t in request.get("tools", [])]:
        return done
    for m in request["messages"]:
        for b in m["content"] if isinstance(m["content"], list) else []:
            if b.get("type") == "tool_result" and int(b["tool_use_id"].split("_")[1]) not in answered:
                note(b)
    i = len(asked)
    if i >= len(STEPS) or len(answered) < i:
        return done
    step = STEPS[i]
    if step.get("before"):
        act(step["before"])
    if step.get("during"):
        threading.Timer(2, act, [step["during"]]).start()
    asked.append(time.time())
    given = {"file_path": step["input"]} if step["tool"] == "Read" else {"command": step["input"].replace("{step}", str(i)), "description": "step", **step.get("more", {})}
    return stream(request.get("model"), {"type": "tool_use", "id": f"toolu_{i}", "name": step["tool"], "input": {}},
                  {"type": "input_json_delta", "partial_json": json.dumps(given)}, "tool_use")


class Model(http.server.BaseHTTPRequestHandler):
    def answer(self):
        body = self.rfile.read(int(self.headers.get("content-length") or 0))
        if self.headers.get("content-encoding") == "gzip":
            body = gzip.decompress(body)
        kind, reply = "application/json", b'{"data": [], "has_more": false, "input_tokens": 1}'
        if self.command == "POST" and self.path.split("?")[0] == "/v1/messages":
            with LOCK:
                kind, reply = "text/event-stream", play(json.loads(body))
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    do_GET = do_POST = do_HEAD = answer

    def log_message(self, *args):
        pass


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True


def terminal(args, env):
    """the session in a terminal of 160 x 50, until 3 s after the last answer; gives every byte that a person would get"""
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(PROJECT)
        os.execvpe(args[0], args, {**env, "TERM": "xterm-256color"})
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))
    end, last, screen = time.time() + PLAN["seconds"], None, b""
    while time.time() < end and not (last and time.time() - last > 3):
        if select.select([fd], [], [], 0.2)[0]:
            try:
                screen += os.read(fd, 65536)
            except OSError:
                break
        if len(answered) == len(STEPS) and not last:
            last = time.time()
    os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)
    text = re.sub(r"\x1b\[[0-9;?>=]*[a-zA-Z]|\x1b\][^\x07]*\x07", " ", screen.decode("utf-8", "replace"))
    return "stopped by the harness" if last else "out of time", sorted({" ".join(x.split()) for x in re.findall(r"[^\n\r]*[Ss]andbox[^\n\r]*", text)})


def printed(args, env):
    """the session with -p; gives what is on stderr and every system message of the stream but the first"""
    try:
        p = subprocess.run(args, cwd=PROJECT, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=PLAN["seconds"])
    except subprocess.TimeoutExpired:
        return "out of time", []
    events = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
    shown = [" ".join(x.split()) for x in p.stderr.splitlines() if x.strip()]
    return p.returncode, shown + [str(e.get("content")) for e in events if e["type"] == "system" and e["subtype"] != "init"]


def told():
    """what the requests say about the sandbox in the middle of a session, outside the answers to calls; the first request is the start"""
    texts = [{b["text"] for m in json.loads(x)["messages"] for b in (m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]) if b.get("type") == "text"}
             for x in bodies if json.loads(x).get("tools")]
    return sorted(t for t in set().union(*texts) - (texts[0] if texts else set()) if "sandbox" in t.lower())


def main():
    AWAY.mkdir()
    server = Server(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    env = {**{k: os.environ[k] for k in ("HOME", "USER", "LANG", "SHELL", "PATH")}, "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_address[1]}", "ANTHROPIC_API_KEY": "dummy-key",
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1", "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1"}
    args = ["claude", "--strict-mcp-config", "--dangerously-skip-permissions"]
    if PLAN["terminal"]:
        end, shown = terminal([*args, PLAN["prompt"]], env)
    else:
        end, shown = printed([*args, "-p", PLAN["prompt"], "--max-turns", str(len(STEPS) + 5), "--output-format", "stream-json", "--verbose", "--no-session-persistence"], env)
    Path("/out/requests.txt").write_text("\n".join(bodies))
    Path("/out/result.json").write_text(json.dumps({"end": end, "shown": shown, "told": told(), "requests to the model": sum(bool(json.loads(x).get("tools")) for x in bodies), "steps": [answered[i] for i in sorted(answered)]}))


main()
