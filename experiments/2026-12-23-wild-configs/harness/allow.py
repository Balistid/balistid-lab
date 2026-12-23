# Existing tool: AgentShield (https://github.com/affaan-m/agentshield): grades one configuration, and does not count many.
"""Of the files with a Read deny rule on .env: how many let an interpreter or every shell command run without asking, by their own allow list or mode? Only sums and rule strings."""
import collections, json, re, sys   # noqa: E401
sys.path.insert(0, "."); sys.dont_write_bytecode = True   # noqa: E702
import classify as C   # noqa: E402
ALL = re.compile(r"Bash(\((\*|:\*|\*:\*)\))?")
ANY = re.compile(r"Bash\((python3?|node|bash|sh|zsh|source|ruby|perl|php|deno|bun|uv run|uv run python3?|poetry run|poetry run python3?)( ?\*|:\*)\)")   # any arguments


def main():
    seen, n, c, rules = {}, 0, collections.Counter(), collections.Counter()
    for r in map(json.loads, open("raw/files.jsonl")):
        if r["path"] == ".claude/settings.json" and not r["fork"]:
            seen[r["repo"].lower()] = r
    for r in seen.values():
        try:
            d, p, s, deny = C.parts(r["text"])
        except ValueError:
            continue
        if not any((m := C.READ.match(x)) and C.ENVFILE.search(m[1]) for x in deny):
            continue
        n += 1
        allow = {x for x in p.get("allow") or [] if isinstance(x, str)} if isinstance(p.get("allow"), list) else set()
        ask = {x for x in p.get("ask") or [] if isinstance(x, str)} if isinstance(p.get("ask"), list) else set()
        blocked = {x for x in {*deny, *ask} if ALL.fullmatch(x) or ANY.fullmatch(x)}
        every, some = {x for x in allow if ALL.fullmatch(x)}, {x for x in allow if ANY.fullmatch(x)} - blocked
        on, code, off = s.get("enabled") is True, bool(d.get("hooks") or d.get("enabledPlugins")), p.get("defaultMode") == "bypassPermissions"
        python = {x for x in some if "python" in x}
        for k, v in {"every shell command": every and not blocked, "an interpreter with any arguments": some, "Python with any arguments": python, "prompts off by defaultMode": off,
                     "any of these": bool(every and not blocked or some or off), "any of these, sandbox off": bool(every and not blocked or some or off) and not on,
                     "any of these, sandbox off, no hooks or plugins": bool(every and not blocked or some or off) and not on and not code}.items():
            c[k] += bool(v)
        rules.update(some | every)
    print(json.dumps({"files with the rule": n, "of them": {k: [v, f"{100 * v / n:.1f} %"] for k, v in c.items()}, "rules": rules.most_common(14)}, indent=1))


main()
