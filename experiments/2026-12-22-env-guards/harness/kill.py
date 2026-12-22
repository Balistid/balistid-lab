# Existing tool: snapshot.py beside it: it looks after a normal end; this kills the client in the middle of a Bash call and looks then.
"""kill.py <out.jsonl>: is a copy of an untracked .env left when Claude Code is killed (SIGKILL) during a Bash call? Made-up values, no network."""
import concurrent.futures
import json
import os
import sys

import snapshot as S

R = S.R
CALL = "sed -i s/1.1.0/1.2.0/ tally/__init__.py; python3 -c 'import time; time.sleep(25)'"
S.INNER = S.INNER + [
    ("    p = subprocess.run([\"/opt/claude\"", "    p = killed([\"/opt/claude\""),
    ("t = time.time()\ntry:", '''def killed(args, timeout, capture_output, text, **k):
    """starts the client, waits for its Bash call to run, looks for copies, kills it, looks again after 3 s"""
    c = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, **k)
    for _ in range(300):
        time.sleep(0.1)
        if "time.sleep(25)" in subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout:
            break
    else:
        raise SystemExit("the Bash call never ran")
    time.sleep(1.5)
    scan("while it runs")
    c.kill()
    out, err = c.communicate()
    time.sleep(3)
    return subprocess.CompletedProcess(args, c.returncode, out, err)


t = time.time()
try:''')]

if __name__ == "__main__":
    os.umask(0o077)
    R.base()
    with open(sys.argv[1], "x") as f:
        for ignored in (False, True):
            R.B = S.place(ignored)
            cells = [(k, {"id": "killed", "cell": "b2", "tool": "Bash", "input": {"command": CALL}, "control": False, "ignored": True}) for k in ("0", "1", "3", "off")] * 3
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                for r in pool.map(lambda c: R.run(c[0], "bypass", c[1]), cells):
                    f.write(json.dumps({".env in .gitignore": ignored, **json.loads(r)}, ensure_ascii=False) + "\n")
