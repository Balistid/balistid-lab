#!/usr/bin/env python3
"""Where does the money of a coding agent go? Reads your own Claude Code transcripts (~/.claude/projects) on this machine and
prints shares of the API-price cost. Python 3.10+, standard library only. It sends nothing anywhere, writes nothing, and prints
no amounts of money, paths, project names, commands, file names or message text: only percentages and counts rounded to their
order of magnitude.

Usage: python3 -I where_the_money_goes.py [transcripts dir]

Prices: platform.claude.com/docs/en/about-claude/pricing, read 18 December 2026 (USD per million tokens: input, 5-minute cache
write, 1-hour cache write, cache hit, output). A subscription is billed differently: here every turn is priced as if paid by API.
Fast mode and US-only inference (inference_geo), which the page prices higher, are not recognised: such turns are priced at the base rates.
Assumptions, printed again at the end: 4 characters of a tool result = 1 token; a tool result is written to the cache in the turn
that first sends it and read in every later turn of the same transcript until the next compaction marker; the rtk estimate takes
the reductions rtk's README listed per kind of command (commit 67a5958) and leaves commands with a pipe as they are."""
import glob
import json
import math
import os
import re
import stat
import sys
from collections import defaultdict
from datetime import datetime

PRICES = {  # model id prefix: (input, write 5m, write 1h, cache hit, output)
    "claude-fable-5-2": (8, 10, 16, 0.20, 40),
    "claude-opus-5-5": (4, 5, 8, 0.20, 20),
    "claude-sonnet-5-5": (2, 2.50, 4, 0.10, 10),
    "claude-haiku-5-5": (0.10, 0.125, 0.20, 0.01, 0.50),  # prompts up to 100 000 tokens
    "claude-opus-4-8": (5, 6.25, 10, 0.50, 25),
}
HAIKU_LONG = (0.50, 0.625, 1, 0.05, 2.50)  # Haiku 5.5, prompts over 100 000 tokens (cache reads and writes count)
CPT = 4.0
MAX_LINE = 64 << 20  # a longer line is skipped and counted
TYPE = re.compile(rb'"type":\s*"(assistant|user|system)"')
BUILTIN = {"Bash", "Read", "Edit", "Write", "Grep", "Glob", "WebFetch", "WebSearch", "Agent", "Task", "TodoWrite", "NotebookEdit",
           "SendMessage", "ExitPlanMode", "Skill", "ToolSearch", "Monitor", "ScheduleWakeup", "TaskStop", "AskUserQuestion"}
BUCKETS = (("under 50 turns", 0, 49), ("50 to 300 turns", 50, 300), ("over 300 turns", 301, 10**9))
# rtk README at commit 67a5958 (30 May 2026), lines 39 to 57, "Token Savings": the later README has no such table
RTK_HIGH = {"ls/tree/find": .80, "cat/head/tail": .70, "grep/rg": .80, "git status/log": .80, "git diff/show": .75,
            "git add/commit/push/pull": .92, "tests": .90, "lint/build": .80, "docker/kubectl": .80}
RTK_LOW = 0.20  # README of 18 Dec 2026, line 131: "every filter has to cut at least 20% to ship"
RULES = [
    ("git add/commit/push/pull", r"git\s+(add|commit|push|pull)\b"), ("git diff/show", r"git\s+(diff|show)\b"),
    ("git status/log", r"git\s+(status|log)\b"),
    ("tests", r"(pytest|python3?\s+-m\s+pytest|cargo\s+test|go\s+test|npm\s+(run\s+)?test|pnpm\s+(run\s+)?test|npx\s+(vitest|jest)|vitest|jest|bun\s+test|rspec|phpunit)\b"),
    ("lint/build", r"(ruff|eslint|tsc|cargo\s+(build|clippy|check)|golangci-lint|npm\s+run\s+(build|lint)|mypy|prettier|rubocop)\b"),
    ("grep/rg", r"(grep|rg|egrep|fgrep)\b"), ("ls/tree/find", r"(ls|tree|find)\b"), ("cat/head/tail", r"(cat|head|tail)\b"),
    ("docker/kubectl", r"(docker\s+(ps|images)|kubectl)\b"),
]
RULES = [(c, re.compile(r)) for c, r in RULES]
PRELUDE = re.compile(r"(cd|export|source|set|ulimit|true|echo|sleep)\b")
WRAP = re.compile(r"(flock(\s+-[A-Za-z]+(\s+\d+)?)*\s+\S+\s+|timeout(\s+--\S+)*\s+\S+\s+|nice(\s+-n\s+\d+)?\s+|uv\s+run\s+|env\s+|time\s+)")


def kind_of_command(cmd):
    """(kind, has a pipe) of the first command that does real work. The command is never stored or printed."""
    if not isinstance(cmd, str):
        return None, False
    for seg in re.split(r"&&|;|\n", cmd):
        seg = re.sub(r"^(\w+=\S+\s+)+", "", seg.strip())
        while WRAP.match(seg):
            seg = WRAP.sub("", seg, count=1)
        if not seg or PRELUDE.match(seg):
            continue
        seg = re.sub(r"^git\s+-C\s+\S+\s+", "git ", seg)
        for c, rx in RULES:
            if rx.match(seg):
                return c, bool(re.search(r"(?<!\|)\|(?!\|)", seg))
        return None, False
    return None, False


def known(model):
    return next((k for k in PRICES if isinstance(model, str) and model.startswith(k)), None)


def price(model, prompt):
    k = known(model)
    return None if k is None else HAIKU_LONG if k == "claude-haiku-5-5" and prompt > 100_000 else PRICES[k]


def count(v):
    """A token count: a non-negative finite integer, anything else is a bad line."""
    if v is None:
        return 0
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 10**12:
        raise ValueError("not a count")
    return v


def group(name):
    if not isinstance(name, str):
        return "other tools"
    return "MCP tools (all servers)" if name.startswith("mcp__") else name if name in BUILTIN else "other tools"


def rough(n):
    """A count rounded down to its order of magnitude, so that the output tells nothing exact about the volume of work."""
    if n < 10:
        return "under 10"
    p = 10 ** int(math.log10(n))
    return f"over {p:,}".replace(",", " ")


def no_float_specials(x):
    raise ValueError("NaN or infinity")


def lines(path, bad):
    """The lines of one regular file, each at most MAX_LINE bytes; longer ones are skipped and counted."""
    try:
        st = os.lstat(path)
    except OSError:
        bad["unreadable files"] += 1
        return
    if not stat.S_ISREG(st.st_mode):
        bad["skipped, not a regular file"] += 1
        return
    try:
        fh = open(path, "rb")
    except OSError:
        bad["unreadable files"] += 1
        return
    with fh:
        while True:
            ln = fh.readline(MAX_LINE + 1)
            if not ln:
                return
            if len(ln) > MAX_LINE:
                bad["lines over the length limit"] += 1
                while ln and not ln.endswith(b"\n"):
                    ln = fh.readline(MAX_LINE)
                continue
            yield ln


def read_file(path, seen, bad):
    """turns (in order, deduplicated by message id), tool results, compaction markers (number of turns before each)."""
    turns, tools, results, compact = {}, {}, [], []
    for ln in lines(path, bad):
        if not TYPE.search(ln):
            continue
        try:
            d = json.loads(ln, parse_constant=no_float_specials)
            if not isinstance(d, dict):
                raise ValueError
            t = d.get("type")
            if t == "system":
                if d.get("subtype") == "compact_boundary":
                    compact.append(len(turns))
                continue
            m = d.get("message")
            if not isinstance(m, dict):
                continue
            c = m.get("content")
            if t == "assistant":
                mid = m.get("id") or d.get("uuid")
                if not isinstance(mid, str):
                    raise ValueError("id")
                if mid in seen and mid not in turns:
                    continue
                u = m.get("usage") or {}
                cc = u.get("cache_creation") or {}
                if not isinstance(u, dict) or not isinstance(cc, dict) or not isinstance(m.get("model", ""), (str, type(None))):
                    raise ValueError("usage")
                got = {k: count(u.get(k)) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}
                got["w1h"] = count(cc.get("ephemeral_1h_input_tokens"))
                new = []
                for b in c if isinstance(c, list) else [] if c is None or isinstance(c, str) else None:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        i = b.get("input") if isinstance(b.get("input"), dict) else {}
                        new.append((b.get("id"), (group(b.get("name")), kind_of_command(i.get("command")) if b.get("name") == "Bash" else (None, False))))
                if mid not in turns:
                    try:
                        ts = datetime.fromisoformat(str(d.get("timestamp")).replace("Z", "+00:00")).timestamp()
                    except ValueError:
                        ts = None
                    turns[mid] = {"t": ts, "model": m.get("model"), "n": len(turns)}
                x = turns[mid]
                for k, v in got.items():   # one message comes in several lines; its usage grows
                    x[k] = max(x.get(k, 0), v)
                for i, v in new:
                    if isinstance(i, str):
                        tools[i] = v
            elif t == "user" and isinstance(c, list):
                found = []   # a line counts whole or not at all
                for b in c:
                    if isinstance(b, dict) and b.get("type") == "tool_result":
                        v = b.get("content")
                        if isinstance(v, str):
                            n = len(v)
                        elif isinstance(v, list):
                            n = sum(len(y["text"]) for y in v if isinstance(y, dict) and y.get("type") == "text" and isinstance(y.get("text"), str))
                        else:
                            n = 0
                        g, k = tools.get(b.get("tool_use_id"), ("other tools", (None, False)))
                        found.append((g, k, n, len(turns)))
                results.extend(found)
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError, OverflowError):
            bad["bad lines skipped"] += 1
    return sorted(turns.values(), key=lambda x: x["n"]), results, compact, list(turns)


def analyse(root):
    files = sorted(glob.glob(glob.escape(root) + "/*/*.jsonl")) + sorted(glob.glob(glob.escape(root) + "/*/*/subagents/*.jsonl"))
    seen, bad = set(), defaultdict(int)
    r = {"usd": defaultdict(float), "model": defaultdict(float), "unpriced": 0, "tool": defaultdict(float), "gap5": 0.0, "gap60": 0.0,
         "bucket": {n: defaultdict(float) for n, _, _ in BUCKETS}, "main": 0, "sub": 0, "turns": 0, "bad": bad}
    for f in files:
        L, results, compact, ids = read_file(f, seen, bad)
        if not L:
            continue
        seen.update(ids)
        r["sub" if "/subagents/" in f else "main"] += 1
        reads, prev_t, total = [0.0], None, 0.0   # reads[i] = cache-hit price summed over turns 1..i
        for i, x in enumerate(L):
            g = lambda k: x.get(k, 0)
            p = price(x["model"], g("input_tokens") + g("cache_creation_input_tokens") + g("cache_read_input_tokens"))
            if p is None:
                r["unpriced"] += 1
                reads.append(reads[-1])
                x["write"] = None
                continue
            w1 = min(g("w1h"), g("cache_creation_input_tokens"))
            w5 = g("cache_creation_input_tokens") - w1
            parts = {"input": g("input_tokens") * p[0], "cache write 5 min": w5 * p[1], "cache write 1 h": w1 * p[2],
                     "cache read": g("cache_read_input_tokens") * p[3], "output": g("output_tokens") * p[4]}
            c = sum(parts.values()) / 1e6
            for k, v in parts.items():
                r["usd"][k] += v / 1e6
            r["model"][known(x["model"])] += c
            total += c
            if i and prev_t and x["t"]:
                for lim, key in ((300, "gap5"), (3600, "gap60")):
                    if x["t"] - prev_t > lim:
                        r[key] += (parts["cache write 5 min"] + parts["cache write 1 h"]) / 1e6
            prev_t = x["t"] or prev_t
            reads.append(reads[-1] + p[3])
            x["write"] = p[2] if w1 > w5 else p[1]
        N = len(L)
        r["turns"] += N
        bk = r["bucket"][next(n for n, a, z in BUCKETS if a <= N <= z)]
        bk["transcripts"] += 1
        bk["usd"] += total
        for g, (kind, piped), n, at in results:
            # it came after `at` turns: turn at+1 sends it and writes it to the cache, turns at+2 .. end read it
            if at >= N or at in compact or L[at]["write"] is None:
                continue
            end = min([k for k in compact if k > at] + [N])
            cost = n / CPT * (L[at]["write"] + reads[end] - reads[at + 1]) / 1e6
            r["tool"][g] += cost
            if g == "Bash":
                bk["bash"] += cost
                if kind and not piped:
                    bk["rtk low"] += cost * RTK_LOW
                    bk["rtk high"] += cost * RTK_HIGH[kind]
    return r


def report(r):
    T = sum(r["usd"].values())
    if not T:
        print("No priced turns found.")
        return
    P = lambda v: f"{100 * v / T:.1f} %"
    print(f"# Where the money goes: {rough(r['main'])} main transcripts, {rough(r['sub'])} subagent transcripts, {rough(r['turns'])} turns\n")
    print("Shares of the API-price equivalent of all priced turns.\n")
    print("| part of the bill | share |\n|---|---|")
    for k, v in sorted(r["usd"].items(), key=lambda kv: -kv[1]):
        print(f"| {k} | {P(v)} |")
    print("\n| model | share |\n|---|---|")
    for k, v in sorted(r["model"].items(), key=lambda kv: -kv[1]):
        print(f"| {k} | {P(v)} |")
    if r["unpriced"]:
        print(f"\nturns of other models, without a price here and left out: {rough(r['unpriced'])}")
    print(f"\ncache written in a turn that came after a pause: over 5 minutes {P(r['gap5'])}, over 60 minutes {P(r['gap60'])} of the bill")
    print("\n| tool results (written once, read until the next compaction) | share of the bill |\n|---|---|")
    for k, v in sorted(r["tool"].items(), key=lambda kv: -kv[1])[:10]:
        print(f"| {k} | {P(v)} |")
    print(f"| all tool results | {P(sum(r['tool'].values()))} |")
    print("\n| transcript length | transcripts | share of the bill | Bash output share of its bill | rtk would save (low to high) |\n|---|---|---|---|---|")
    for n, _, _ in BUCKETS:
        x = r["bucket"][n]
        if x["usd"]:
            print(f"| {n} | {rough(x['transcripts'])} | {P(x['usd'])} | {100 * x['bash'] / x['usd']:.1f} % | {100 * x['rtk low'] / x['usd']:.1f} to {100 * x['rtk high'] / x['usd']:.1f} % |")
    if r["bad"]:
        print("\nskipped: " + ", ".join(f"{k} {rough(v)}" for k, v in sorted(r["bad"].items())))
    print("\nAssumptions: 4 characters = 1 token; a tool result is written to the cache in the turn that first sends it and read in every"
          " later turn until the next compaction marker; rtk reductions are those its README listed per kind of command at commit"
          " 67a5958 (low: 20 % for every listed kind), commands with a pipe are left as they are; prices as of 18 Dec 2026; fast mode and US-only inference (inference_geo), which cost more, are not priced.")


if __name__ == "__main__":
    report(analyse(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.claude/projects")))
