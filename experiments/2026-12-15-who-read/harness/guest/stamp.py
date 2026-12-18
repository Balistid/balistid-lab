# Existing tool: inotifywait (inotify-tools): says that a log changed, not which audit event became readable.
"""When does an audit event become readable: stamp.py <out> <audit.log> <laurel log>. Looks every 20 ms and writes
'<epoch> <a|l> <event id>' at the first sight of each event in each file. No path or content is written."""
import os
import re
import sys
import time

ID = re.compile(rb'(?:audit\(|"ID":")(\d+\.\d+:\d+)')
out = open(sys.argv[1], "w", buffering=1)
files = [{"tag": t, "path": p, "f": None, "ino": 0, "rest": b"", "last": b""} for t, p in zip("al", sys.argv[2:4])]


def opened(s, end):
    s["f"] = open(s["path"], "rb")
    s["ino"] = os.fstat(s["f"].fileno()).st_ino
    if end:
        s["f"].seek(0, 2)


def drain(s):
    data = s["rest"] + s["f"].read()
    now = time.time()
    *lines, s["rest"] = data.split(b"\n")
    for ln in lines:
        m = ID.search(ln)
        if m and m[1] != s["last"]:
            s["last"] = m[1]
            out.write(f"{now:.3f} {s['tag']} {m[1].decode()}\n")


for s in files:
    opened(s, True)
while True:
    for s in files:
        drain(s)
        try:
            if os.stat(s["path"]).st_ino != s["ino"]:  # rotated: the rest of the old file first
                drain(s)
                opened(s, False)
        except FileNotFoundError:
            pass
    time.sleep(0.02)
