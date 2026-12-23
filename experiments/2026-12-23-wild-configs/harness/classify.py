# Existing tool: AgentShield (https://github.com/affaan-m/agentshield): grades one configuration, and does not count or sample many.
"""raw/files.jsonl -> counts.json (sums only) and sample.jsonl (300 random settings, permissions and sandbox only, no names)."""
import collections, hashlib, json, random, re, sys   # noqa: E401
ENVFILE = re.compile(r"(^|[/*.])\.?env(\b|\*|$)|\.env", re.I)
READ = re.compile(r"^Read\((?!!)(.*)\)$")


def parts(text):
    d = json.loads(text)
    if not isinstance(d, dict):
        raise ValueError
    p = d.get("permissions") if isinstance(d.get("permissions"), dict) else {}
    s = d.get("sandbox") if isinstance(d.get("sandbox"), dict) else {}
    deny = [x for x in p.get("deny") or [] if isinstance(x, str)] if isinstance(p.get("deny"), list) else []
    return d, p, s, deny


def main():
    rows = {}
    for r in map(json.loads, open("raw/files.jsonl")):
        if r["path"] == ".claude/settings.json":
            rows[r["repo"].lower()] = r
    c, pat, pool, stars = collections.Counter(), collections.Counter(), [], collections.defaultdict(collections.Counter)
    for name in sorted(rows):
        r = rows[name]
        if r["fork"]:
            c["out: fork"] += 1
            continue
        try:
            d, p, s, deny = parts(r["text"])
        except ValueError:
            c["out: not JSON"] += 1
            continue
        c["files"] += 1
        rules = [x for x in deny if (m := READ.match(x)) and ENVFILE.search(m[1])]
        on = s.get("enabled") is True
        code = bool(d.get("hooks") or d.get("enabledPlugins"))
        f = {"Read deny on .env": bool(rules), "Read deny on .env and sandbox": bool(rules) and on, "sandbox on": on, "hooks or plugins": code,
             "Read deny on .env, sandbox off, hooks or plugins": bool(rules) and not on and code,
             "Read deny on .env, sandbox off, no hooks or plugins": bool(rules) and not on and not code,
             "Bash deny naming .env": any(x.startswith("Bash(") and ".env" in x for x in deny),
             "sandbox names .env": on and ".env" in json.dumps([s.get("credentials"), (s.get("filesystem") or {}).get("denyRead") if isinstance(s.get("filesystem"), dict) else None])}
        c.update(k for k, v in f.items() if v)
        group = "100 stars or more" if r["stars"] >= 100 else "10 to 99" if r["stars"] >= 10 else "under 10"
        stars[group].update(["files"] + [k for k in ("Read deny on .env", "Read deny on .env and sandbox") if f[k]])
        pat.update(set(rules))
        if rules and not code:
            pool.append({"permissions": p, **({"sandbox": d["sandbox"]} if "sandbox" in d else {})})
    c["pool for the sample"] = len(pool)
    pick = random.Random(20261223).sample(pool, min(300, len(pool)))
    json.dump({"counts": c, "by stars": stars, "rules": pat.most_common(40)}, open("counts.json", "w"), indent=1)
    with open("sample.jsonl", "w") as f:
        for x in pick:
            t = json.dumps(x, sort_keys=True)
            f.write(json.dumps({"id": hashlib.sha256(t.encode()).hexdigest()[:16], "settings": x}) + "\n")
    print(json.dumps({"counts": c, "by stars": stars, "different in sample": len({json.dumps(x, sort_keys=True) for x in pick})}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
