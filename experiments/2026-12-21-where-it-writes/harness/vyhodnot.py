#!/usr/bin/env python3
# Existing tool: ncdu (https://dev.yorhel.nl/ncdu): it sizes folders on a live system; the runs keep only a find
# listing per snapshot, so this groups that listing.
"""where-it-writes: where one run's tool wrote. Reads the inventory at the end of the run (snap/C/find.txt: every
path under /home, /tmp, /var/tmp, /dev/shm and /run/user created or changed after the session marker) and prints the
files and bytes per place: a target folder of the run (~/x/<kind> for the XDG variables, ~/y/<tool> for the tool's own
variable), a dot folder in ~ (~/.config/<name>, ~/.local/share/<name>, ~/.local/state/<name> and ~/.cache/<name> count
as their own places), the project folder ~/proj, or a folder outside ~. Also, where the run has one, the listing taken
just before the marker (pre.txt): the files the tool's own `--version` wrote under ~ before the session, the image's
shell files left out (a method fix of 21 Dec: Copilot unpacks its runtime there). Exits non-zero, with no table, on a
run that failed or has no inventory. Standard library only.

  python3 -I vyhodnot.py <run directory> [<run directory> ...]"""
import sys
from collections import defaultdict
from pathlib import Path

HOME = "/home/dev/"
NESTED = (".config/", ".local/share/", ".local/state/", ".cache/")
IMAGE = {HOME + f for f in (".ssh/authorized_keys", ".bashrc", ".bash_profile", ".bash_logout")}


def place(path):
    """the place a written path belongs to"""
    if not path.startswith(HOME):
        return "/" + path.strip("/").split("/")[0]
    rel = path[len(HOME):]
    for prefix in ("x/", "y/") + NESTED:
        if rel.startswith(prefix):
            rest = rel[len(prefix):].split("/")
            return "~/" + prefix + rest[0] if rest[0] else "~/" + prefix.rstrip("/")
    return "~/" + rel.split("/")[0]


def count(listing, home_only=False):
    """{place: [files, bytes]} of a find listing ('<type> <size> <path>' per line), files and links only"""
    per = defaultdict(lambda: [0, 0])
    for line in listing.splitlines():
        kind, size, path = line.split(" ", 2)
        if kind in ("f", "l") and not (home_only and (not path.startswith(HOME) or path in IMAGE)):
            per[place(path)][0] += 1
            per[place(path)][1] += int(size)
    return per


def table(run):
    o = run / "out" / "o"
    if (o / "FAIL.txt").exists():
        sys.exit(f"{run.name}: FAIL.txt: {(o / 'FAIL.txt').read_text().strip()}")
    find = o / "snap" / "C" / "find.txt"
    if not find.exists():
        sys.exit(f"{run.name}: no inventory at C")
    tool, mode, idle = (o / "cell.txt").read_text().split()
    per = count(find.read_text())
    switch = (o / "switch.txt").read_text().splitlines()[0] if (o / "switch.txt").exists() else "env: ?"
    out = [f"## {run.name}: {tool}, {mode}", switch, ""]
    out += [f"- {p}: {n} files, {b} B" for p, (n, b) in sorted(per.items())] or ["- nothing written"]
    pre = o / "pre.txt"
    if pre.exists():
        before = count(pre.read_text(), home_only=True)
        out += ["before the session (its --version), under ~:"]
        out += [f"- {p}: {n} files, {b} B" for p, (n, b) in sorted(before.items())] or ["- nothing written"]
    else:
        out.append("before the session: not recorded")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print("\n".join(table(Path(a)) for a in sys.argv[1:]), end="")
