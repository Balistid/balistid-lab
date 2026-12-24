#!/usr/bin/env python3
# Existing tool: stackness.dev, "Git SHA-256 repository compatibility" (https://stackness.dev/blog): tests git libraries, not everyday tools.
"""One row of the table, in a closed box without a network, a git server on 127.0.0.1 inside:

  python3 -I run.py uv.install            # every arm of the row, three runs each, beside the published outcome
  python3 -I run.py uv.install sha1 git3  # only these arms
  python3 -I run.py                       # the list of rows

The tools must lie in ~/.cache/balistid-lab/git-sha256 (or $TOOLS), in the versions that versions.json names.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import table

R = Path(os.environ.get("TOOLS") or Path.home() / ".cache/balistid-lab/git-sha256")
NEW_PNPM = Path(os.environ.get("NEW_PNPM") or R / "pnpm-new")   # the folder that holds pnpm 12.30.1


def box(row, arms, runs, out):
    bind = lambda how, *paths: [x for p in paths for x in (how, p, p)]
    subprocess.run(["timeout", "-k", "5", "600", "bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
                    "--overlay-src", f"{R}/ruby/usr", "--overlay-src", "/usr", "--ro-overlay", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64", "--symlink", "usr/bin", "/sbin",
                    *bind("--ro-bind", "/etc/ld.so.cache"), *bind("--ro-bind-try", "/etc/php", "/etc/ssl", "/etc/ca-certificates"), *[x for f in ("passwd", "group", "hosts") for x in ("--ro-bind", f"{HERE}/etc/{f}", f"/etc/{f}")],
                    "--proc", "/proc", "--dev", "/dev", "--size", "1500000000", "--tmpfs", "/tmp", "--tmpfs", "/run", "--dir", "/tmp/home", "--ro-bind", str(R), str(R), "--ro-bind-try", str(NEW_PNPM), "/opt/pnpm-new",
                    "--ro-bind", str(HERE), "/w", "--bind", out, "/out", "--setenv", "HOME", "/tmp/home", "--setenv", "PATH", f"{R}/bin:/usr/bin", "--setenv", "LANG", "C.UTF-8", "--setenv", "TERM", "xterm-256color", "--setenv", "R", str(R),
                    "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--chdir", "/tmp", "--", f"{R}/pyenv/main/bin/python", "/w/inside.py", row, str(runs), *arms], check=True)


def main(args):
    data = table.load()
    if not args or args[0] not in data or set(args[1:]) - set(data[args[0]]):
        raise SystemExit(__doc__ + "\n" + "\n".join(f"  {r}: {', '.join(data[r])}" for r in data))
    row, arms = args[0], args[1:] or list(data[args[0]])
    with tempfile.TemporaryDirectory(prefix="git-sha256-") as out:
        box(row, arms, 3, out)
        runs = [json.loads(x) for x in (Path(out) / f"{row}.jsonl").read_text().splitlines()]
    same = True
    for arm in arms:
        mine, published = sorted({r["outcome"] for r in runs if r["arm"] == arm}), sorted({r["outcome"] for r in data[row][arm]})
        same &= mine == published
        print(f"{table.ARMS[arm]}: {', '.join(mine)}" + ("" if mine == published else f", published: {', '.join(published)}"))
    print("as published" if same else "NOT as published")
    return int(not same)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
