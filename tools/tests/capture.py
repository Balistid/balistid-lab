# Existing tool: none found (searched audit-testsuite and auditd's ausearch/aureport options, 2026-12-11); none writes a synthetic audit log.
"""A whole guest audit log around a test's events, as the sandbox-walls harnesses export one: auditd's start, the
rules added, the events, the rules removed, with every serial in order and the times of a boot of its own."""
import itertools
import re

BOOT = itertools.count(1)
STAMP = re.compile(r"audit\(\d+\.\d+:\d+\)")


def whole(events, added, kernel="7.3.6-arch1-1"):
    """the log text of a new boot; events are record blocks in order and get the serials after the rules'"""
    start = 1796300000 + 1000 * next(BOOT)
    config = ("type=CONFIG_CHANGE msg=audit(0.0:0): auid=0 ses=1 op={}_rule key=\"x\" list=4 res=1\n"
              "type=SYSCALL msg=audit(0.0:0): arch=c000003e syscall=44 success=yes exit=1 a0=3 a1=0 a2=0 a3=0 "
              "items=0 ppid=1 pid=2 auid=0 uid=0 gid=0 euid=0 suid=0 fsuid=0 egid=0 sgid=0 fsgid=0 tty=(none) ses=1 "
              "comm=\"auditctl\" exe=\"/usr/bin/auditctl\" key=(null)\n")
    blocks = [config.format("add")] * added + list(events) + [config.format("remove")] * added
    out = [f"type=DAEMON_START msg=audit({start}.000:7000): op=start ver=4.1.2 format=raw kernel={kernel} res=success\n"]
    out += [STAMP.sub(f"audit({start + n // 1000}.{n % 1000:03d}:{n})", block) for n, block in enumerate(blocks, 3)]
    return "".join(out)
