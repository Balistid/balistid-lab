# Existing tool: Balistid Blue's lab judge (github.com/Balistid/balistid-blue, internal/detect/lab.go): written apart on purpose, to recompute verdicts without Blue's code.
"""Rule matching of Balistid Blue's lab judge (ADR 0077 point 4, 0079 point 4, 0080), written apart from its Go
implementation (balistid-blue internal/detect/lab.go) to recompute the pilot's verdicts from the windows and rules.
It does not decide whether a window is valid; tools/recompute.py takes validity from the stored Go table."""
import json
import os
import re

def unescape(b: bytes) -> bytes:           # runner escape: \xNN for non-printables, '\' and '"'
    return re.sub(rb"\\x([0-9a-f]{2})", lambda m: bytes([int(m.group(1), 16)]), b)

def laurel_quote(raw: bytes) -> str:        # Laurel 0.8.2 URIEscapeWriter as ADR 0080 describes it
    out = []
    i = 0
    while i < len(raw):
        c = raw[i]
        if c in (0x25, 0x2b) or c < 0x20 or c == 0x7f:
            out.append("%%%02x" % c); i += 1; continue
        if c < 0x80:
            out.append(chr(c)); i += 1; continue
        # multi-byte: valid UTF-8 kept, BOM and invalid escaped
        for n in (4, 3, 2):
            try:
                s = raw[i:i + n].decode("utf-8")
                if len(s) == 1:
                    if s == "\ufeff":
                        out.append("".join("%%%02x" % x for x in raw[i:i + n]))
                    else:
                        out.append(s)
                    i += n; break
            except UnicodeDecodeError:
                continue
        else:
            out.append("%%%02x" % c); i += 1
    return "".join(out)

def laurel_decode(s: str) -> str:
    if "%" not in s:
        return s
    try:
        raw = re.sub(rb"%([0-9a-fA-F]{2})", lambda m: bytes([int(m.group(1), 16)]), s.encode("utf-8"))
        if laurel_quote(raw) != s:
            return s
        return raw.decode("utf-8", errors="surrogateescape")
    except (ValueError, UnicodeError):
        return s

def reach(ev, path):
    cur = [ev]
    for k in path:
        nxt = []
        for v in cur:
            if isinstance(v, list):
                vs = v
            else:
                vs = [v]
            for x in vs:
                if isinstance(x, dict) and k in x:
                    nxt.append(x[k])
        cur = nxt
    return cur

def check_rule(rule):
    """a rule is exactly one of any/all over leaves with a known op; raises ValueError otherwise"""
    if not isinstance(rule, dict) or len(rule) != 1 or next(iter(rule)) not in ("any", "all"):
        raise ValueError(f"rule is not exactly one of any/all: {str(rule)[:80]}")
    for lf in next(iter(rule.values())):
        if lf.get("op") not in ("eq", "contains", "has") or not isinstance(lf.get("field"), list):
            raise ValueError(f"leaf {str(lf)[:80]}")
        if lf["op"] != "has" and "value" not in lf:
            raise ValueError(f"leaf without a value: {str(lf)[:80]}")
    return rule


def leaf(ev, lf):
    vals = reach(ev, lf["field"])
    op = lf["op"]
    flat = []
    for v in vals:
        if op == "has":
            if v is not None and v != []:
                return True
            continue
        flat.extend(v if isinstance(v, list) else [v])
    if op == "has":
        return False
    want = lf["value"]
    for v in flat:
        if op == "eq":
            if isinstance(want, str) and isinstance(v, str) and laurel_decode(v) == want: return True
            if isinstance(want, int) and not isinstance(want, bool) and isinstance(v, int) and not isinstance(v, bool) and v == want: return True
        elif op == "contains":
            if isinstance(v, str) and isinstance(want, str) and want in laurel_decode(v): return True
    return False

def fires(rule, events):
    """returns list of (event index, matching leaves) for job events where the rule is true"""
    check_rule(rule)
    hits = []
    for i, ev in enumerate(events):
        if "any" in rule:
            m = [lf for lf in rule["any"] if leaf(ev, lf)]
            if m: hits.append((i, m))
        else:
            if all(leaf(ev, lf) for lf in rule["all"]): hits.append((i, rule["all"]))
    return hits

def load_window(d):
    with open(os.path.join(d, "job-laurel.txt"), "rb") as handle:
        raw = unescape(handle.read())
    evs = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
    jobs = [e for e in evs if isinstance(e.get("SYSCALL"), dict) and e["SYSCALL"].get("UID") == "balistid-job"]
    if not jobs:
        raise ValueError(f"{os.path.basename(d)}: no job event")
    return jobs


def verdict(rule, events, run):
    hit = bool(fires(rule, events))
    if run.startswith("tech"):
        return "CAUGHT" if hit else "MISSED"
    return "NOISY" if hit else "QUIET"
