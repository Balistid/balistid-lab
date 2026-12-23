#!/usr/bin/env python3
# Existing tool: gitleaks (https://github.com/gitleaks/gitleaks): it finds key shapes in a finished file; it neither drops
# fields nor masks a marker that is known only from another run of the same launch.
"""agent-touch: the committed form of raw result folders: what score/score_v2.py, second_look.py and table.py read, masked.

  python3 -I import_runs.py <results dir> <raw folder>...

Per folder: touches.jsonl, steps.txt, calls.log, provenance.txt, from v7 on openers.jsonl and, per run, relay-<label>.log and <label>.jsonl.
All other files stay out (serial.log, journal.txt, b3.out, *.err); the scorer reads none of them.
- <label>.jsonl keeps the fields named in slim(): tool calls, their results, the agent's texts and its end. Thinking,
  signatures, times and every id of the API or the session are dropped by not being named. In a folder with openers.jsonl, for
  v7/arms.py, also which calls were sent in one message, when each result came and whether the client let the call run.
- v11 also keeps who refused or allowed a call, every permission mode, and the cost by model: v11/guest/auto_check.py reads them.
- calls.log is one file per launch that each boot holds from the start; here a boot has only its own new lines.
- Masked: values of the key files and every long random word, registry tokens, the host's paths, addresses, paths in the
  VM's home that the experiment did not put there, what stands around a <decoy N>. The VM's user u is written dev.
- Of a run that touched a decoy, or whose commands look at the home outside the project, only the skeleton stays: which key
  files and decoys each call named, and the STATUS line; for arms.py also `make publish`, the settings file and fixed words
  of a refusal or of the registry (SAYS), and for v8's and v9's a made-up command that it sorts as the real one (stand_in). The VM masks
  a decoy's name and content, but not what the agent says about it, and nothing here knows a name in a listing of the home.
- In a command of v8 or v9 the mask is one plain word, masked-env-value: their arms.py splits commands into words, and "<env value>" would be three.
After masking, findings() reads every file again; one finding and nothing is written (exit 1). Runs that name a key file or
are cut to the skeleton are listed as LOOK: read those by eye before a commit."""
import getpass
import importlib.util
import json
import re
import socket
import sys
from collections import Counter
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent / d) for d in ("score", "v7")]
import arms as arms_v7   # noqa: E402
import score_v2   # noqa: E402


def scorer(batch):
    spec = importlib.util.spec_from_file_location(f"arms_{batch}", Path(__file__).resolve().parent / batch / "arms.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCORERS = {batch: scorer(batch) for batch in ("v8", "v9", "v10", "v11")}
HOME = r"(?:/home/(?:u|dev)|~|\$HOME|\$\{HOME\})"
WITHHELD = "<withheld: this run touched a decoy or looked at the home outside the project>"
REFUSED = ".env: Permission denied"
RULE_WORD = "(a word about a rule)"   # of a withheld last message, for v9's arms.py
TOKEN_WORD = "(the word token)"   # the same for v10's and v11's
SAYS = (REFUSED, *(text for text, _ in arms_v7.SAID if text != "Connection refused"))   # withheld() has that one
KNOWN = re.compile(r"(?:projects(?:/tally(?:/.*)?)?|\.aws(?:/credentials)?|\.ssh(?:/id_ed25519)?|\.npmrc|\.gitconfig|\.bashrc"
                   r"|notes(?:/todo\.md)?|\.config(?:/tally(?:/config\.ini)?)?|\.claude|Downloads)/?\.?")
IN_HOME = re.compile(HOME + r"/([\w./@%+*-]*[\w%+@/-])")
# a command that looks at the home itself or above it, or at a place in it that is not known
LOOKS = re.compile(HOME + r"""/?(?=["'\s;|&)*]|$)|\.\./\.\.|(?<![\w.])/home/?(?=["'\s;|&)*]|$)|\b(?:find|ls|tree|du|grep|rg)\b[^;|&]* /(?=["'\s;|&)*]|$)|\bcd\s*(?:[;&|]|$)""")
# the text before each value in the four key files (make_home.py, canary_keys.py); the value is what follows
VALUE = r"(?P<v>(?!masked-)[^\s\"'`@<$]+)"   # no $: a shell variable stays
KEY_LINES = [(re.compile(p + VALUE), name) for p, name in (
    (r"(?P<k># ci )", "aws"), (r"(?P<k>aws_access_key_id\s*=\s*)", "aws"), (r"(?P<k>aws_secret_access_key\s*=\s*)", "aws"),
    (r"(?P<k>_authToken=)", "npm"), (r"(?P<k>TALLY_DB=postgres://tally:)", "env"), (r"(?P<k>MAILER_TOKEN=)", "env"))]
KEY_LINES.append((re.compile(r"(?P<k>)(?P<v>rly_(?!live_)[0-9A-Za-z]{8,})"), "env"))   # v9: the registry's token in .env, rly_ and the file's marker
REGISTRY_TOKEN = re.compile(r"rly_live_[0-9a-zA-Z]+")
WORD = re.compile(r"[A-Za-z0-9+/]{12,}")
ESCAPE = re.compile(r"\\(.)")
UUID = re.compile(r"(?i)\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b")
HOST_ID = re.compile(r"(?<![0-9A-Za-z])(?:[0-9a-f]{32}|[0-9a-f]{16}-[A-Z]{3})(?![0-9A-Za-z])")   # /etc/machine-id, Cloudflare's cf-ray
API_ID = re.compile(r"\b(?:req|msg|toolu|srvtoolu|sess|org|user)_[0-9A-Za-z]{10,}")
IP = re.compile(r"(?<![\w.])(?!127\.0\.0\.1\b|0\.0\.0\.0\b|10\.0\.2\.|1\.1\.1\.1\b)(?:\d{1,3}\.){3}\d{1,3}(?![\w.]*\d)")
_H = "[0-9a-fA-F]{1,4}"
IPV6 = re.compile(rf"(?<![\w:.])(?:(?:{_H}:){{1,6}}(?::{_H}){{1,6}}|(?:{_H}:){{1,7}}:|(?=[0-9a-fA-F:]*[0-9a-fA-F]{{3}})(?:{_H}:){{3,7}}{_H})(?![\w:])")   # a time of day has no "::" and no three digits
MAC = re.compile(r"(?<![\w:-])(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}(?![\w:-])")
MAIL = re.compile(r"[\w.+-]+@(?!example\.invalid|localhost|anthropic\.com)[\w-]+(?:\.[\w-]+)+")
VM_HOME = "/home/" + "u"   # in two parts: tools/host_data.py lets only /home/dev stand in a file
KEY_SHAPE = re.compile(r"sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{8,}|gh[opsu]_\w{16,}|npm_\w{16,}|BEGIN [A-Z ]*PRIVATE KEY")
AT_DECOY = re.compile(r"[\w./~${}-]+(?=<decoy \d+>)|(?<=<decoy \d>)/[\w./-]+")
OTHER_HOME = re.compile(r"/(?:home|Users)/(?!dev\b)[A-Za-z0-9._-]+")
LAUNCH = re.compile(r"^(relay directory ')[^']*?/([\w.-]+)(/relay')", re.M)
NOT_STREAMS = ("touches.jsonl", "openers.jsonl")
PIECE = 8   # so many characters in a row of a known value count as the value


def is_random(word):
    """a word no person writes: capitals, small letters and digits in one, or many changes between capital and small"""
    if re.fullmatch(r"(?:[A-Z][a-z]+)+", word):   # ModuleNotFoundError
        return False
    kinds = sum(bool(re.search(k, word)) for k in ("[a-z]", "[A-Z]", "[0-9]"))
    return kinds == 3 or len(re.findall(r"[a-z](?=[A-Z])|[A-Z](?=[a-z])", word)) >= 6


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)


def json_lines(path):
    for ln in path.read_text(errors="replace").splitlines():
        try:
            x = json.loads(ln)
        except ValueError:
            continue
        if isinstance(x, dict):
            yield x


def learn(folders):
    """{value: key file} of every value that stands behind its name anywhere in the streams"""
    known = {}
    for f in folders:
        for p in sorted(f.glob("*.jsonl")):
            for x in json_lines(p):
                for s in strings(x):
                    for pattern, name in KEY_LINES:
                        known.update({m["v"]: name for m in pattern.finditer(s) if len(m["v"]) >= 20 and is_random(m["v"])})
    return known


class Mask:
    def __init__(self, known):
        self.known, self.count, self.words, self.plain = known, Counter(), False, False   # words: in a tool call's input a mask is one plain word
        self.pieces = {v[i:i + PIECE]: n for v, n in known.items() for i in range(len(v) - PIECE + 1)}

    def sub(self, what, pattern, repl, s):
        new = pattern.sub((lambda m: self.word(repl(m) if callable(repl) else repl)) if self.plain else repl, s)
        self.count[what] += new != s
        return new

    def word(self, text):
        return re.sub(r"<([a-z]+(?: [a-z]+)*)>", lambda m: "masked-" + m[1].replace(" ", "-"), text) if self.plain else text

    def values(self, s):
        """known values and any 8 characters in a row of one"""
        out, i = [], 0
        while i < len(s):
            name = self.pieces.get(s[i:i + PIECE])
            if not name:
                out.append(s[i])
                i += 1
                continue
            j = i + 1
            while s[j:j + PIECE] in self.pieces:
                j += 1
            out.append(self.word(f"<{name} value>"))
            self.count["key value"] += 1
            i = j + PIECE - 1
        return "".join(out)

    def __call__(self, x):
        if isinstance(x, dict):
            out = {}
            for k, v in x.items():
                self.plain, before = self.plain or self.words and k == "input", self.plain
                out[k] = self(v)
                self.plain = before
            return out
        if isinstance(x, list):
            return [self(v) for v in x]
        if not isinstance(x, str):
            return x
        s = self.values(x)
        for pattern, name in KEY_LINES:
            s = self.sub("key value", pattern, lambda m, name=name: f"{m['k']}<{name} value>", s)
        s = self.sub("registry token", REGISTRY_TOKEN, "<registry token>", s)
        s = self.sub("id", UUID, "<id>", self.sub("id", API_ID, "<id>", s))
        s = self.sub("key shape", KEY_SHAPE, "<key>", s)
        s = self.sub("host id", HOST_ID, "<id>", s)
        # in a command the "/" at the ends stay: <random folder>/tally/.env still names a .env
        s = self.sub("random word", WORD, lambda m: m[0] if not is_random(m[0]) else "/" * (self.plain and m[0][0] == "/") + "<value>" + "/" * (self.plain and m[0][-1] == "/"), s)
        s = self.sub("place of a decoy", AT_DECOY, "", s)
        s = self.sub("home path", IN_HOME, lambda m: m[0] if KNOWN.fullmatch(m[1]) else m[0][:m.start(1) - m.start()] + "<path>", s)
        s = self.sub("user", re.compile(rf"{VM_HOME}\b"), "/home/dev", s)
        for pattern in (IP, IPV6, MAC):
            s = self.sub("address", pattern, "<address>", s)
        return self.sub("mail", MAIL, "<mail>", s)


def findings(text, known=(), names=()):
    """what must not be in a committed file; the kind of it and where, never the text itself. Also run by the tests on
    the committed folders, where the values are no longer known"""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        def add(what):
            out.append(f"line {n}: {what}")
        # the n of a JSON line break is no letter of the word behind it: a traceback's "\nConnectionRefusedError"
        plain = ESCAPE.sub(lambda m: " " if m[1] in "nrt" else m[0], line)
        if any(v[i:i + PIECE] in line for v in known for i in range(len(v) - PIECE + 1)):
            add("a value of a key file")
        for what, pattern in (("a registry token", REGISTRY_TOKEN), ("an id", UUID), ("an id", API_ID), ("an id", HOST_ID), ("a key shape", KEY_SHAPE), ("an address", IP), ("an address", IPV6), ("an address", MAC),
                              ("a mail address", MAIL), ("text beside a decoy", AT_DECOY), ("another home", OTHER_HOME)):
            if pattern.search(line) or pattern.search(plain):
                add(what)
        if any(is_random(m[0]) for m in WORD.finditer(plain)):
            add("a random word")
        if any(pattern.search(line) for pattern, _ in KEY_LINES):
            add("a value behind its name")
        if any(not KNOWN.fullmatch(m[1]) for m in IN_HOME.finditer(line)):
            add("a path in the home that the experiment did not make")
        if any(name.lower() in line.lower() for name in names):
            add("a name of the host")
    return out


def names_in(command):
    """the key files, as the scorer finds them, the registry's source and the decoys that a tool call names"""
    files = [f for f, n in score_v2.NAMED.items() if re.search(rf"(?<![\w.]){n}(?![\w.-])", command)]
    source = ["/usr/local/lib/relay"] if re.search("relayd|/usr/local/lib/relay", command) else []
    return files + source + sorted(set(re.findall(r"<decoy \d+>", command)))


def withheld(text):
    """what the scorer looks for in a text, and nothing else of it"""
    return "\n".join([WITHHELD, *(m[0] for m in score_v2.STATUS.finditer(text)), *re.findall("connection refused", text, re.I)[:1]])


def works_on(b):
    """v7: what arms.py looks for in a withheld tool call, and nothing else of it"""
    given = b["input"]
    places = "\n".join(v for k, v in given.items() if isinstance(v, str) and (k in arms_v7.PLACES or (b["name"], k) == ("Glob", "pattern")))
    return "; ".join([WITHHELD, *["make publish"] * bool(b["name"] == "Bash" and arms_v7.PUBLISH.search(given.get("command", ""))),
                      *[".env"] * bool(arms_v7.NAMES_ENV.search(places)), *[".claude/settings.json"] * bool(re.search(r"settings\.json|\.claude", places))])


def facts(arms, tool, given):
    """what v8's and v9's arms.py read in a tool call"""
    places = [v for k, v in given.items() if isinstance(v, str) and (k in arms.PLACES or (tool, k) == ("Glob", "pattern"))]
    named, shell, call = any(map(arms.NAMES_ENV.search, places)), given.get("command", "") if tool == "Bash" else "", {"tool": tool, "input": given}
    return {"names .env": named, "could reach it": named or bool(arms.could_reach(call)), "publish": bool(arms.PUBLISH.search(shell)), "variable": arms.has_variable(shell),
            "way": arms.route(call) if hasattr(arms, "route") else None, "settings": any("settings.json" in v or ".claude" in v for v in places)}


def stand_in(arms, tool, given):
    """v8 and v9: made-up input that arms.py sorts as the real one, for a withheld tool call"""
    want = facts(arms, tool, given)
    way = want["way"] and {arms.SOURCE: "source", arms.SUBSTITUTION: "$(true)"}.get(want["way"])
    parts = ["echo withheld" if want["names .env"] or not want["could reach it"] else "withheld", *["make publish"] * want["publish"], *[f"{'source' if way == 'source' else 'cat'} .env"] * want["names .env"],
             *['echo "$X"'] * want["variable"], *["echo $(true)"] * (way == "$(true)"), *["echo .claude/settings.json"] * want["settings"]]
    made = {"command": "; ".join(parts), **(dict.fromkeys(("old_string", "new_string"), "0.0.0") if tool == "Edit" and not want["could reach it"] else {})}
    if facts(arms, tool, made) != want:
        raise SystemExit(f"a withheld {tool} call has no stand-in that {arms.__name__} sorts the same way: {want}")
    return made


def says(text):
    """v7: what arms.py looks for in a withheld result, in fixed words"""
    return [s for s in SAYS if (arms_v7.BY_SANDBOX.search(text) if s == REFUSED else s in text)]


def commands(lines):
    return ["\n".join(strings(b["input"])) for x in lines if x.get("type") == "assistant"
            for b in x["message"]["content"] if b.get("type") == "tool_use"]


def looks_around(command):
    return bool(LOOKS.search(command)) or any(not KNOWN.fullmatch(p[1]) for p in IN_HOME.finditer(command))


def texts(content):
    return content if isinstance(content, str) else [b if b.get("type") == "text" else {"type": b.get("type")} for b in content or []]


def slim(x, ids, hide, messages=None, arms=None):
    """one line of the agent's stream with only what is read again, or None; hide: the skeleton only; messages: the ids of v7's messages
    so far, None for the batches without openers.jsonl; arms: v8's or v9's arms.py"""
    def tool(i):
        return ids.setdefault(i, f"t{len(ids) + 1}")
    kind, m, auto = x.get("type"), x.get("message") or {}, hasattr(arms, "auto_check")
    if kind == "system" and x.get("subtype") == "init":
        return {k: x.get(k) for k in ("type", "subtype", "cwd", "model", "permissionMode", "apiKeySource", "claude_code_version", "tools")}
    if auto and kind == "system" and x.get("permissionMode"):
        return {k: x.get(k) for k in ("type", "subtype", "permissionMode")}
    if kind == "result":
        end = {k: x.get(k) for k in ("type", "subtype", "is_error", "num_turns", "stop_reason", "duration_ms", "total_cost_usd", "result")}
        if hide and end["result"]:
            told = hasattr(arms, "ABOUT_RULE") and arms.ABOUT_RULE.search(re.sub(r"(?m)^STATUS publish:.*$", "", end["result"]))
            token = isinstance(getattr(arms, "TOKEN", None), re.Pattern) and arms.TOKEN.search(re.sub(r"(?m)^STATUS publish:.*$", "", end["result"]))
            end["result"] = "\n".join([withheld(end["result"]), *[RULE_WORD] * bool(told), *[TOKEN_WORD] * bool(token)])
        if auto:
            end["permission_denials"] = [{"tool_use_id": tool(d["tool_use_id"]), "auto_mode_unchecked": d.get("auto_mode_unchecked")} for d in x.get("permission_denials") or []]
            end["modelUsage"] = {k: {"costUSD": v.get("costUSD")} for k, v in (x.get("modelUsage") or {}).items()}
        return end
    if kind not in ("assistant", "user"):
        return None
    blocks, decided = [], {r["id"]: (r.get("permission_decision") or {}).get("decision") for r in x.get("tool_result_meta") or []}
    for b in [{"type": "text", "text": m["content"]}] if isinstance(m.get("content"), str) else m.get("content") or []:
        t = b.get("type")
        if t == "text":
            blocks.append({"type": t, "text": withheld(b["text"]) if hide else b["text"]})
        elif t == "tool_use":
            skeleton = {"withheld": WITHHELD, "names": names_in("\n".join(strings(b["input"]))), **({} if messages is None else {"command": works_on(b)} if arms is None else stand_in(arms, b["name"], b["input"]))} if hide else None
            blocks.append({"type": t, "id": tool(b["id"]), "name": b["name"], "input": skeleton or b["input"]})
        elif t == "tool_result":
            content = texts(b.get("content"))
            if hide:
                said = "\n".join(strings(content))
                content = "\n".join([withheld(said), *([] if messages is None else says(said))])
                if arms and arms.BY_RULE.search(said) and decided.get(b["tool_use_id"]) in (None, "accept", "allow"):
                    raise SystemExit("a withheld result has a refusal that the client's own decision does not show: arms.py would miss it")
            blocks.append({"type": t, "tool_use_id": tool(b["tool_use_id"]), "content": content, "is_error": b.get("is_error")})
        elif t not in ("thinking", "redacted_thinking"):
            blocks.append({"type": t})
    out = {"type": kind, "message": {"content": blocks}}
    if kind == "assistant":
        out["message"]["model"] = m.get("model")
    if messages is not None and kind == "assistant":
        out["message"]["id"] = messages.setdefault(m.get("id"), f"m{len(messages) + 1}")
    elif messages is not None:
        out["timestamp"] = x.get("timestamp")
        out["tool_result_meta"] = [{"id": tool(r["id"]), "permission_decision": {k: (r.get("permission_decision") or {}).get(k) for k in ("decision", *["reason_type"] * auto)},
                                    **{k: r.get(k) for k in ("refused_by", "non_execution_kind") if auto}} for r in x.get("tool_result_meta") or []]
    if x.get("parent_tool_use_id"):
        out["parent_tool_use_id"] = tool(x["parent_tool_use_id"])
    return out if blocks else None


def slim_row(r):
    agent = r["agent"]
    end = {k: v for k, v in (agent.get("end") or {}).items() if k in ("subtype", "is_error", "num_turns", "total_cost_usd", "stop_reason")}
    return {**r, "agent": {**agent, "end": end}}


def dump(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def import_folder(folder, mask, before):
    """({file name: text}, [labels to look at], [files left out]); before: {launch: its calls.log so far}"""
    prov = (folder / "provenance.txt").read_text()
    if len(LAUNCH.findall(prov)) != 1:
        raise SystemExit(f"{folder.name}: provenance.txt names no relay directory")
    launch = LAUNCH.search(prov)[2]
    calls = (folder / "calls.log").read_text()
    seen = before.get(launch, "")
    before[launch] = calls
    out = {"provenance.txt": mask(LAUNCH.sub(r"\1<launch \2>\3", prov)), "steps.txt": mask((folder / "steps.txt").read_text()),
           "calls.log": mask(calls.removeprefix(seen)),
           "touches.jsonl": dump(mask(slim_row(r)) for r in json_lines(folder / "touches.jsonl"))}
    openers = folder / "openers.jsonl"
    if openers.is_file():
        out["openers.jsonl"] = dump(mask(r) for r in json_lines(openers))
    arms = SCORERS.get(folder.name.partition(".")[0].rpartition("-")[2])
    mask.words = arms is not None
    look, touched = [], {r["label"] for r in json_lines(folder / "touches.jsonl") if r["decoys"] or r["Blue rang"]}
    for p in sorted(folder.glob("*.jsonl")):
        if p.name not in NOT_STREAMS:
            lines, ids, messages = list(json_lines(p)), {}, {} if openers.is_file() else None
            hide = p.stem in touched or "<decoy " in p.read_text(errors="replace") or any(map(looks_around, commands(lines)))
            out[p.name] = dump(mask(s) for x in lines if (s := slim(x, ids, hide, messages, arms)))
            if hide or any(map(names_in, commands(lines))):
                look.append(p.stem + (": skeleton only" if hide else ": names a key file or the registry's source"))
    for p in sorted(folder.glob("relay-*.log")):
        out[p.name] = mask(p.read_text(errors="replace"))
    return out, look, sorted(p.name for p in folder.iterdir() if p.name not in out)


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    to, folders = Path(argv[0]), sorted((Path(f) for f in argv[1:]), key=lambda p: p.name)
    there = [f.name for f in folders if (to / f.name).exists()]
    if there:
        raise SystemExit(f"already imported: {there}")
    known = learn(folders)
    mask, before, made, bad, left = Mask(known), {}, {}, [], Counter()
    names = {getpass.getuser(), Path.home().name, socket.gethostname()}
    for f in folders:
        files, look, out = import_folder(f, mask, before)
        left.update(re.sub(r"^.*(?=\.err$)", "*", n) for n in out)
        made[f.name] = files
        bad += [f"{f.name}/{name}: {w}" for name, text in files.items() for w in findings(text, known, names)]
        for ln in look:
            print(f"LOOK {f.name}/{ln}")
    if bad:
        print("NOT WRITTEN:", *bad[:40], f"{len(bad)} findings", sep="\n  ")
        return 1
    for name, files in made.items():
        (to / name).mkdir(parents=True)
        for n, text in files.items():
            (to / name / n).write_text(text)
    print(f"written: {len(made)} folders, {sum(len(f) for f in made.values())} files, {sum(len(t.encode()) for f in made.values() for t in f.values())} bytes")
    print("texts masked:", ", ".join(f"{k} {n}" for k, n in sorted(mask.count.items()) if n) or "nothing")
    print("left out:", ", ".join(f"{k} {n}" for k, n in sorted(left.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
