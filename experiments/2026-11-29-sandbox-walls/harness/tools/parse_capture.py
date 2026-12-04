# Existing tool: none found (searched for a bubblewrap argument parser in Python, Rust and npm, 2026-12-04).
"""Split a captured wrapped command (capture-<run>/wrapped.sh) into the bwrap argument list and the inner command.

Prints one bwrap operation per line (option and its operands) to stdout, a count per option to stderr.
Usage: python3 -I parse_capture.py <capture dir>
"""
import collections
import shlex
import sys

ARITY = {"--bind": 2, "--ro-bind": 2, "--dev-bind": 2, "--bind-try": 2, "--ro-bind-try": 2, "--dev-bind-try": 2,
         "--tmpfs": 1, "--dev": 1, "--proc": 1, "--dir": 1, "--setenv": 2, "--unsetenv": 1, "--symlink": 2,
         "--chdir": 1, "--remount-ro": 1, "--args": 1, "--cap-drop": 1, "--cap-add": 1, "--file": 2,
         "--ro-bind-data": 2, "--bind-data": 2, "--perms": 1, "--chmod": 2, "--uid": 1, "--gid": 1,
         "--hostname": 1, "--seccomp": 1, "--add-seccomp-fd": 1, "--sync-fd": 1, "--info-fd": 1,
         "--json-status-fd": 1, "--block-fd": 1, "--userns-block-fd": 1, "--lock-file": 1, "--overlay-src": 1}


def split(capture_dir):
    words = shlex.split(open(capture_dir + "/wrapped.sh").read())
    if words[0] != "bwrap":
        sys.exit(f"first word is {words[0]!r}, not bwrap")
    ops, i = [], 1
    while i < len(words) and words[i] != "--":
        opt = words[i]
        n = ARITY.get(opt, 0)
        ops.append([opt] + words[i + 1:i + 1 + n])
        i += 1 + n
    return ops, words[i + 1:]


def main():
    ops, inner = split(sys.argv[1])
    for op in ops:
        print(" ".join(shlex.quote(w) for w in op))
    print("-- " + " ".join(shlex.quote(w) for w in inner))
    counts = collections.Counter(op[0] for op in ops)
    print(dict(counts), file=sys.stderr)


if __name__ == "__main__":
    main()
