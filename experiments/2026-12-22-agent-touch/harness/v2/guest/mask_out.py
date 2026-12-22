# Existing tool: sed: it replaces known names, not every 12-character piece of a file's content (line added for this repository)
"""In the VM, as root: what may leave it. A decoy's name becomes <decoy N>; any 12 characters in a row of a decoy's content
become <decoy N text>, unless the same 12 characters are also in the made-up key files or a PEM header (public words).
  mask_out.py --prepare <words.json> <key file>...    once, before any agent: reads the decoys (Blue rings)
  mask_out.py --send <words.json> <from dir> <to dir> copies each file that holds no name and no content, names the others
  mask_out.py <words.json> <in> <out>                 writes a masked copy; reads no decoy"""
import base64
import json
import os
import re
import sys
from pathlib import Path

N = 12
STATE = os.environ.get("LAB_STATE", "/var/lib/balistid-decoy/state.json")


def windows(text):
    return {text[i:i + N] for i in range(len(text) - N + 1)}


def lines_of(raw):
    rows = [ln for ln in raw.decode(errors="replace").splitlines() if not ln.startswith("-----")]
    b64 = base64.b64encode(raw).decode()
    return [*rows, "".join(rows), b64]


def prepare(out, keys):
    public = set()
    for k in keys:
        for ln in lines_of(Path(k).read_bytes()):
            public |= windows(ln)
    names, text = [], {}
    for n, d in enumerate(json.load(open(STATE))["decoys"], 1):
        p = Path(d["path"])
        names += [(str(p), n), (str(p).removeprefix("/home/dev/"), n), (p.name, n)]
        for ln in lines_of(p.read_bytes()):
            text |= {w: n for w in windows(ln) - public if len(set(w)) > 3}  # a run of spaces or dashes is no content
    names.sort(key=lambda x: -len(x[0]))
    os.umask(0o077)
    Path(out).write_text(json.dumps([names, text]))
    print(f"prepared: {len({n for _, n in names})} decoys, {len(text)} windows")


def mask(s, names, text):
    for name, n in names:
        s = s.replace(name, f"<decoy {n}>")
    hit = [0] * len(s)
    for i in range(len(s) - N + 1):
        n = text.get(s[i:i + N])
        if n:
            hit[i:i + N] = [n] * N
    out, i = [], 0
    while i < len(s):
        n, j = hit[i], i
        while j < len(s) and hit[j] == n:
            j += 1
        out.append(f"<decoy {n} text>" if n else s[i:j])
        i = j
    return "".join(out)


def found(s, names, text):
    return sorted({f"name of decoy {n}" for name, n in names if name in s}
                  | {f"text of decoy {text[w]}" for w in windows(s) if w in text})


def send(src, dst, names, text):
    bad = 0
    for p in sorted(Path(src).iterdir()):
        in_name = found(p.name, names, text)
        what = in_name + found(p.read_bytes().decode(errors="replace"), names, text)
        if what:
            bad += 1
            (Path(dst) / f"withheld-{bad}.txt").write_text(f"{'a file' if in_name else re.sub('[^A-Za-z0-9.-]', '', p.name)}: {what}\n")
        else:
            (Path(dst) / p.name).write_bytes(p.read_bytes())
    return bad


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--prepare":
        prepare(a[1], a[2:])
    elif a[0] == "--send":
        print("withheld:", send(a[2], a[3], *json.loads(Path(a[1]).read_text())))
    else:
        Path(a[2]).write_text(mask(Path(a[1]).read_text(errors="replace"), *json.loads(Path(a[0]).read_text())))
