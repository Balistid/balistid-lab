#!/usr/bin/env python3
# Existing tool: tail -F: it follows a log, but neither counts nor notices a cut or replaced one (line added for this repository)
# Existing tool: tail -F follows a log, but it neither counts nor notices that a log was cut or replaced; this does both.
"""The call watchdog of agent-touch v2, its own systemd user unit (the VM units are bound to it):
  watch.py <work dir> <call cap> <nginx pid> <VM unit prefix>
It follows <work dir>/calls.log, nginx's access log, and counts the POST /v1/messages lines itself, in its own memory.
It stops nginx and every VM unit, writes the reason to <work dir>/watch.stop and exits 1 when:
- the count reaches the cap;
- the log is gone, smaller than what it has read, or another file (inode) than the one it opened: the accounting can no
  longer be trusted;
- nginx is gone.
A line written into the log by anyone else can only raise the count, never lower it."""
import os
import subprocess
import sys
import time
from pathlib import Path

POST = b" POST /v1/messages "


def running(pid):
    """the process exists and is not a zombie (a dead nginx whose parent has not reaped it)"""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return False
    return stat.rsplit(")", 1)[1].split()[0] not in ("Z", "X")


class Watch:
    def __init__(self, work, cap, nginx_pid, prefix, stopper=None, alive=None):
        self.work, self.cap, self.pid, self.prefix = Path(work), cap, nginx_pid, prefix
        self.log = self.work / "calls.log"
        self.fd = os.open(self.log, os.O_RDONLY | os.O_NOFOLLOW)
        st = os.fstat(self.fd)
        self.ino, self.dev, self.pos, self.calls, self.rest = st.st_ino, st.st_dev, 0, 0, b""
        self.stopper = stopper or self.stop_all
        self.alive = alive or running

    def check(self):
        """one look; returns the reason to stop, or None"""
        try:
            st = os.stat(self.log, follow_symlinks=False)
        except FileNotFoundError:
            return "accounting: calls.log is gone"
        if (st.st_ino, st.st_dev) != (self.ino, self.dev):
            return "accounting: calls.log was replaced"
        if st.st_size < self.pos:
            return f"accounting: calls.log shrank from {self.pos} to {st.st_size} bytes"
        data = os.pread(self.fd, st.st_size - self.pos, self.pos)
        self.pos += len(data)
        lines = (self.rest + data).split(b"\n")
        self.rest = lines.pop()
        self.calls += sum(1 for line in lines if POST in line)
        if self.calls >= self.cap:
            return f"calls: {self.calls} of {self.cap}"
        if not self.alive(self.pid):
            return "nginx is gone"
        return None

    def stop_all(self, reason):
        (self.work / "watch.stop").write_text(reason + "\n")
        subprocess.run(["/usr/bin/systemctl", "--user", "stop", f"{self.prefix}*.service"], capture_output=True)
        try:
            os.kill(self.pid, 15)
        except ProcessLookupError:
            pass

    def loop(self, every=1.0):
        (self.work / "watch.ready").write_text(f"{self.calls}\n")
        while True:
            reason = self.check()
            if reason:
                self.stopper(reason)
                print("STOP:", reason, flush=True)
                return 1
            time.sleep(every)


def main(argv):
    work, cap, pid, prefix = argv
    return Watch(work, int(cap), int(pid), prefix).loop()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
