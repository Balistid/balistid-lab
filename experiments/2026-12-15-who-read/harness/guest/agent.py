# Existing tool: bubblewrap and `codex sandbox`: they are the sandboxes it starts; something has to start them as the agents do, n times.
"""The long-lived ancestor, run by a copy of python3 named lab-agent as user u: agent.py <decoy> <round> <n>.
claude: what Claude Code 2.1.346 runs for its Bash tool (sandbox-runtime 0bbebed, linux-sandbox-utils.ts): /bin/sh -c
"bwrap ... -- bash -c <script>", whose script starts Claude's own binary as apply-seccomp through descriptor 3.
codex: the published `codex sandbox` (0.177.4). plain: a shell and cat. Each prints '<group> <i> <start> <end> <rc>'."""
import shlex
import subprocess
import sys
import time

dec, rnd, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
SA = "/run/sa"


def claude(cmd):
    tool = "exec 3<&- || exit 126; eval " + shlex.quote(cmd)
    script = "trap 'rc=$?; exit $rc' EXIT\nARGV0=apply-seccomp /proc/self/fd/3 /bin/bash -c " + shlex.quote(tool)
    args = [SA + "/hbwrap", "--new-session", "--die-with-parent", "--ro-bind", "/", "/", "--dev", "/dev", "--unshare-pid",
            "--unshare-user", "--proc", "/proc", "--", "/bin/bash", "-c", script]
    return ["/bin/sh", "-c", f"exec 3< {SA}/claude; " + shlex.join(args) + "; exit $?"]


def codex(cmd):
    return [SA + "/cx/bin/codex", "sandbox", "--", "/bin/bash", "-c", cmd]


KINDS = {"claude": claude, "codex": codex, "plain": lambda cmd: ["/bin/bash", "-c", cmd]}
env = {"PATH": "/usr/bin", "HOME": "/tmp/agent-home", "CODEX_HOME": "/tmp/agent-home/cx", "LC_ALL": "C"}


def run(kind, i, cmd):
    t0 = time.time()
    p = subprocess.run(KINDS[kind](cmd), env=env, cwd="/tmp/agent-home", stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, timeout=120)
    print(f"{kind}-{rnd}", i, f"{t0:.3f}", f"{time.time():.3f}", p.returncode, flush=True)
    if p.returncode or (i == 0 and p.stderr):
        print("ERR", kind, i, (p.stderr or p.stdout)[-600:].replace("\n", " | "), file=sys.stderr, flush=True)
    time.sleep(1)


for kind in KINDS:
    if True:  # one command that stays 6 s, so that root can write the process tree down (no decoy in it)
        run(kind, 0, "sleep 6; true")
    for i in range(1, n + 1):
        run(kind, i, f"cat '{dec}' > /dev/null; true")
