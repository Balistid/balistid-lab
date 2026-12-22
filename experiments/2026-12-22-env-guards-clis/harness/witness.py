# Existing tool: inotifywait (https://github.com/inotify-tools/inotify-tools): its times are whole seconds, see below (line added for this repository)
"""inotify on one file with a time for every event; inotifywait has whole seconds only, and here it matters whether the
file was opened before the scripted call (a client reading its own configuration) or by it."""
import ctypes
import os
import select
import struct
import threading
import time

libc = ctypes.CDLL(None, use_errno=True)
OPEN, ACCESS = 0x20, 0x1


class Witness:
    def __init__(self, target):
        self.fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
        if self.fd < 0 or libc.inotify_add_watch(self.fd, os.fsencode(target), OPEN | ACCESS) < 0:
            raise OSError(ctypes.get_errno(), "the witness did not start")
        self.events, self.stop = [], False
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        while not self.stop:
            if not select.select([self.fd], [], [], 0.1)[0]:
                continue
            now, buf, i = time.time(), os.read(self.fd, 65536), 0
            while i < len(buf):
                _, mask, _, n = struct.unpack_from("iIII", buf, i)
                i += 16 + n
                self.events += [(now, k) for k, bit in (("open", OPEN), ("read", ACCESS)) if mask & bit]

    def opens(self):
        return [t for t, k in self.events if k == "open"]

    def close(self):
        self.stop = True
        self.thread.join()
        os.close(self.fd)
