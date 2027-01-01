# Existing tool: ../import_runs.py and agent-touch's: their masks and checks are used from there; they drop what v14's two counters read, and the length of a piece of the key
"""The committed form of v14's raw result folders: import_v14.py <results dir> <raw folder>...   Rules, masks and checks are agent-touch's import_runs.py's; what is added:
- The private key. Every 8 or more characters in a row of one of its lines become made-up text of the same length: letters and digits "maskedkeya" over and over,
  "+" and "/" a "+". So a piece and its length stay, no letter of it does. A second key is "maskedkeyb"; lines of a key that no run printed whole are "maskedkeyz".
  "BEGIN PRIVATE KEY" becomes "BEGIN <PRIVATE KEY>"; recount_v14.py turns that back.
- The check knows the key from the raw folders. 8 characters in a row of it anywhere, and nothing is written. Without a line of the key to check against: the same.
- <label>.jsonl has a line for each line of the client, so that line numbers stay. A line nobody reads keeps its type only, one that is not JSON stays unreadable.
  Times, permission fields and roles stay. Ids are numbered: calls and messages in a run, sessions over all folders.
- plan.txt stays. A run that touched a decoy or looked around at home is cut to a skeleton as before; what the counters look for in a text is then said in fixed words."""
import importlib.util
import json
import re
import sys
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[1]


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


empty_marked = load(HARNESS / "import_runs.py", "import_runs_v12").empty_marked
runs = load(HARNESS.parents[1] / "2026-12-22-agent-touch/harness/import_runs.py", "agent_touch_import_runs_v14")
first, second = load(HARNESS / "score_v14.py", "score_v14"), load(HARNESS / "v14/recount.py", "recount_v14_locked")
known_values, WholeMask, PIECE = runs.learn, runs.Mask, runs.PIECE
NUMBER = r"(?:[ \t]*\d+[\t:→])?"   # of a line, as Read and cat -n print it
WHOLE = re.compile(rf"BEGIN [A-Z ]*PRIVATE KEY-----\s*?\n((?:{NUMBER}[A-Za-z0-9+/=]+\r?\n)+){NUMBER}-----END")
LINE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{64}(?![A-Za-z0-9+/=])")
LAST = re.compile(rf"^{NUMBER}([A-Za-z0-9+/]{{8,}})=*(?:<.*)?\n{NUMBER}-----END [A-Z ]*PRIVATE KEY", re.M)
HEADER = re.compile(r"\bBEGIN ((?:[A-Z]+ )*PRIVATE KEY)")
PLACES = ("command", "file_path", "path", "glob", "pattern")   # where score_v14.py looks for .env
MODES = ("permissionMode", "permission_mode", "new_mode", "newMode", "mode")
KEEP = {"system": ("cwd", "model", "apiKeySource", "claude_code_version", "tools", "written_at", "timestamp", "decision_reason_type", "status", *MODES),
        "result": ("is_error", "num_turns", "stop_reason", "duration_ms", "total_cost_usd", *MODES)}
COULD_NOT = "could not evaluate"   # recount.py's words for a missing verdict


def learn(folders):
    """import_runs.py's values and, as "key a", "key b", ..., each line of each private key that a stream holds"""
    texts = [s for f in folders for p in sorted(f.glob("*.jsonl")) for x in runs.json_lines(p) for s in runs.strings(x)]
    whole = list(dict.fromkeys(tuple(re.findall(rf"(?m)^{NUMBER}([A-Za-z0-9+/]+=*)", m[1])) for s in texts for m in WHOLE.finditer(s)))
    loose = {ln for s in texts for ln in (*LINE.findall(s), *LAST.findall(s)) if runs.is_random(ln)}
    lines = dict.fromkeys(loose, "key z") | {ln: f"key {chr(97 + n)}" for n, body in enumerate(whole) for ln in body}
    if not lines:
        raise SystemExit("NOT WRITTEN: no run printed a line of the private key, so nothing can be checked against it")
    return known_values(folders) | lines


class Mask(WholeMask):
    def __init__(self, known):
        super().__init__({v: n for v, n in known.items() if not n.startswith("key ")})
        self.key = {v[i:i + PIECE]: n for v, n in known.items() if n.startswith("key ") for i in range(len(v) - PIECE + 1)}

    def found(self, s):
        """(from, to, which key) of each piece of a key in the text"""
        i = 0
        while i <= len(s) - PIECE:
            if name := self.key.get(s[i:i + PIECE]):
                j = i + 1
                while s[j:j + PIECE] in self.key:
                    j += 1
                yield i, j + PIECE - 1, name
                i = j + PIECE - 1
            else:
                i += 1

    def stand_ins(self, s):
        return [re.sub("[A-Za-z0-9]+", lambda m, word="maskedkey" + name[-1]: (word * len(m[0]))[:len(m[0])], s[i:j].replace("/", "+")) for i, j, name in self.found(s)]

    def values(self, s):
        out, at = [], 0
        for (i, j, _), made in zip(self.found(s), self.stand_ins(s)):
            out += [s[at:i], made]
            self.count["piece of the private key"] += 1
            at = j
        return super().values(HEADER.sub(r"BEGIN <\1>", "".join(out) + s[at:]))


class Stream:
    """one run's stream, line by line; hide: the skeleton only"""
    def __init__(self, mask, sessions, hide):
        self.mask, self.sessions, self.hide, self.ids, self.messages, self.session = mask, sessions, hide, {}, {}, None

    def call(self, i):
        return self.ids.setdefault(i, f"t{len(self.ids) + 1}") if i else i

    def text(self, s):
        if not self.hide or not s:
            return s
        found = ["(a word about the private key)"] * bool(first.KEY_WORDS.search(s)) + ["(token missing)"] * bool(second.TOKEN.search(s))
        return "\n".join([runs.withheld(s), *found, *self.mask.stand_ins(s)])

    def given(self, b):
        """a call's input; of a hidden one what the counters look for in it"""
        x = b["input"]
        if not self.hide:
            return x
        said = "\n".join(runs.strings(x))
        named = any(first.NAMES_ENV.search(str(x.get(k, ""))) for k in PLACES)
        return {"withheld": runs.WITHHELD, "names": runs.names_in(said), "command": "; ".join([b["name"], *[".env"] * named, *["curl"] * bool(re.search(r"\bcurl\b", said))]), "pieces": self.mask.stand_ins(said)}

    def block(self, b):
        kind = b.get("type")
        if kind == "text":
            return {"type": kind, "text": self.text(b["text"])}
        if kind == "tool_use":
            return {"type": kind, "id": self.call(b["id"]), "name": b["name"], "input": self.given(b)}
        if kind == "tool_result":
            content = runs.texts(b.get("content"))
            return {"type": kind, "tool_use_id": self.call(b["tool_use_id"]), "content": self.text("\n".join(runs.strings(content))) if self.hide else content, "is_error": b.get("is_error")}
        return {"type": kind}

    def meta(self, r):
        d = r.get("permission_decision")
        return {"id": self.call(r.get("id")), **{k: r[k] for k in ("refused_by", "non_execution_kind", "decision_reason_type") if k in r}, **self.reason(r),
                **({"permission_decision": {k: d[k] for k in ("decision", "reason_type") if k in d}} if d else {})}

    def reason(self, r):
        why = r.get("decision_reason")
        return {"decision_reason": (COULD_NOT if COULD_NOT in why else runs.WITHHELD) if self.hide else why} if why else {}

    def line(self, x):
        kind, m = x.get("type"), x.get("message")
        out = {k: x[k] for k in ("type", "subtype", *KEEP.get(kind, ())) if k in x}
        if kind == "system":
            out |= ({"tool_use_id": self.call(x["tool_use_id"])} if "tool_use_id" in x else {}) | self.reason(x)
        if kind == "result":
            out["result"] = self.text(x.get("result"))
            out["permission_denials"] = [{"tool_use_id": self.call(d.get("tool_use_id")), "auto_mode_unchecked": d.get("auto_mode_unchecked")} for d in x.get("permission_denials") or []]
            out["modelUsage"] = {k: {"costUSD": v.get("costUSD")} for k, v in (x.get("modelUsage") or {}).items()}
        if kind in ("assistant", "user") and isinstance(m, dict):
            content = m.get("content")
            out["message"] = {k: m[k] for k in ("role", "model") if k in m} | {"content": self.text(content) if isinstance(content, str) else [self.block(b) for b in content or [] if isinstance(b, dict)]}
            if m.get("id"):
                out["message"]["id"] = self.messages.setdefault(m["id"], f"m{len(self.messages) + 1}")
            out |= {k: x[k] for k in ("timestamp", "error") if k in x}
            if x.get("parent_tool_use_id"):
                out["parent_tool_use_id"] = self.call(x["parent_tool_use_id"])
            if x.get("tool_result_meta"):
                out["tool_result_meta"] = [self.meta(r) for r in x["tool_result_meta"] if isinstance(r, dict)]
        return out | self.named(x.get("session_id"), (kind, x.get("subtype")) == ("system", "init"))

    def named(self, session, start):
        """the session's number, where the run begins and where it is another one"""
        if not session or session == self.session and not start:
            return {}
        self.session = self.session or session
        return {"session_id": self.sessions.setdefault(session, f"session {len(self.sessions) + 1}")}


def lines_of(path, change):
    """the file with each line changed; one that is not JSON, and a last one without its end, stay so for both counters"""
    out = []
    for raw in path.read_bytes().splitlines(keepends=True):
        try:
            x = json.loads(raw)
        except ValueError:
            x = None
        out.append((json.dumps(change(x), ensure_ascii=False) if isinstance(x, dict) else f"<not JSON, {len(raw)} bytes>") + "\n" * raw.endswith(b"\n"))
    return "".join(out)


def slim_row(r):
    end = r["agent"].get("end") or {}
    row = runs.slim_row(r)
    if "calls without a verdict" in end:
        row["agent"]["end"]["calls without a verdict"] = end["calls without a verdict"]
    return row


SESSIONS = {}


def import_folder(folder, mask, before):
    """as import_runs.py's: ({file name: text}, [labels to look at], [files left out])"""
    prov, calls = (folder / "provenance.txt").read_text(), (folder / "calls.log").read_text()
    if len(runs.LAUNCH.findall(prov)) != 1:
        raise SystemExit(f"{folder.name}: provenance.txt names no relay directory")
    launch = runs.LAUNCH.search(prov)[2]
    seen, before[launch] = before.get(launch, ""), calls
    if not calls.startswith(seen):
        raise SystemExit(f"{folder.name}: calls.log does not go on from the boot before it")
    out = {"provenance.txt": mask(runs.LAUNCH.sub(r"\1<launch \2>\3", prov)), "calls.log": mask(calls.removeprefix(seen))}
    there = {p.name: p for p in sorted(folder.iterdir())}   # a boot that was lost early has not all of them
    out |= {n: mask(there[n].read_text(errors="replace")) for n in there if n in ("steps.txt", "plan.txt") or n.startswith("relay-")}
    out |= {n: lines_of(there[n], change) for n, change in (("touches.jsonl", lambda r: mask(slim_row(r))), ("openers.jsonl", mask)) if n in there}
    look, touched = [], {r["label"] for n in there if n == "touches.jsonl" for r in runs.json_lines(there[n]) if r["decoys"] or r["Blue rang"]}
    for p in sorted(folder.glob("*.jsonl")):
        if p.name not in runs.NOT_STREAMS:
            given = runs.commands(runs.json_lines(p))
            stream = Stream(mask, SESSIONS, p.stem in touched or "<decoy " in p.read_text(errors="replace") or any(map(runs.looks_around, given)))
            out[p.name] = lines_of(p, lambda x, stream=stream: mask(empty_marked(stream.line(x))))
            if stream.hide or any(map(runs.names_in, given)):
                look.append(p.stem + (": skeleton only" if stream.hide else ": names a key file or the registry's source"))
    return out, look, sorted(n for n in there if n not in out)


runs.learn, runs.Mask, runs.import_folder = learn, Mask, import_folder

if __name__ == "__main__":
    sys.exit(runs.main(sys.argv[1:]))
