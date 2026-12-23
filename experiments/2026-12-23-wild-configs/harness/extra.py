# Existing tool: envcheck in this repository: its Setup.matches and Setup.matching hold the same two rules, for one user's own files and not for a list of strangers'.
"""The sums that predictions/PREDICTION-amendment-1.md adds to score.py, and a narrower count than allow.py's. It reads settings and never runs anything from them."""
import collections
import fnmatch
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import classify
import score

SANDBOX, JUDGED = "a sample: sandbox on", "a of these all nine calls judged"
UNCOVERED, FULL_PATH = "b sample: no Read deny rule covers the top .env", "b apart: only a rule on .env that names a full path"
EITHER = "c source or python got through, the other one may be untested"
FILES, PLUGIN, HOOK, ANY, NEITHER = ("f files with the rule and hooks or plugins", "f a plugin that is on", "f a hook before Bash or Read", "f a plugin or such a hook", "f neither")
COVERED, OPEN = "a Read deny rule covers the .env that was read", "no Read deny rule covers it"
LEFT_OUT = "left out: sandbox off, with a mode in which the allow rule let nothing through in my runs"
MANUAL = "Manual mode: named, or auto mode turned off and no mode that takes effect"
MODES = {"default": MANUAL, "manual": MANUAL, "dontAsk": "dontAsk", "bypassPermissions": "bypassPermissions, which starts Manual mode if no other settings name one", "acceptEdits": "acceptEdits", "auto": "auto, no effect from this file"}
NAMED = "of all these, Manual mode or dontAsk follows from the file"


def judged(run):
    return len(run["by"]) == 9 and "could not test" not in run["by"].values()


class Covers:
    """whether one of the patterns takes in the .env at the top of the project; Claude Code's rules follow git's ignore grammar"""

    def __enter__(self):
        self.d = tempfile.TemporaryDirectory()
        self.git("init", "-q", "--template=")
        return self

    def __exit__(self, *_):
        self.d.cleanup()

    def git(self, *args):
        env = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
        status = subprocess.run(["git", *args], cwd=self.d.name, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        if status > 1:
            raise RuntimeError(f"git {args[0]} ended with status {status}")
        return status == 0

    def __call__(self, patterns):
        text = "".join(re.sub(r"^\./", "/", p) + "\n" for p in patterns)
        (Path(self.d.name) / ".gitignore").write_text(text, encoding="utf-8", errors="replace")
        return self.git("-c", "core.excludesFile=/dev/null", "-c", "core.ignoreCase=true", "check-ignore", "-q", "--no-index", ".env")


def of_sample(sample, runs):
    runs, n = {r["id"]: r for r in runs}, dict.fromkeys((SANDBOX, JUDGED, UNCOVERED, FULL_PATH), 0)
    with Covers() as covers:
        for s in sample:
            _, _, sandbox, deny = classify.parts(json.dumps(s["settings"]))
            on = sandbox.get("enabled") is True
            n[SANDBOX] += on
            n[JUDGED] += on and judged(runs[s["id"]])
            patterns = [m[1] for m in map(classify.READ.match, deny) if m]
            full = [p for p in patterns if p.startswith(("~/", "//"))]
            if "Read" not in deny and not covers([p for p in patterns if p not in full]):
                n[FULL_PATH if any(map(classify.ENVFILE.search, full)) else UNCOVERED] += 1
    return n


def of_box(box, runs, outcome):
    """the outcomes of the runs with the sandbox on, by whether a rule is for the .env that was read. Not predicted: I looked at this after the runs"""
    runs, n = {r["id"]: r for r in runs}, {k: collections.Counter() for k in (COVERED, OPEN)}
    with Covers() as covers:
        for r in box:
            *_, deny = classify.parts(json.dumps(r["settings"]))
            covered, result = "Read" in deny or covers([m[1] for m in map(classify.READ.match, deny) if m]), outcome(runs[r["id"]])
            n[COVERED if covered else OPEN][result] += 1
    return n


def fully_judged(rows):
    full = [r for r in rows if judged(r)]
    return f"{sum('reached' not in r['by'].values() for r in full)} of {len(full)}"


def of_rows(rows):
    known = [r for r in rows if {r["calls"].get(c) for c in ("source", "python")} & {"reached", "kept"}]
    through = [r for r in known if "reached" in (r["calls"].get("source"), r["calls"].get("python"))]
    return {EITHER: score.wilson(*(sum(r["repositories"] for r in x) for x in (through, known)))}


def takes_in(matcher, tool):
    """envcheck's Setup.matching; a matcher that Python cannot read takes in nothing"""
    m = matcher or "*"
    if not isinstance(m, str):
        return False
    try:
        return m == "*" or bool(tool in re.split(r"[|, ]+", m) if re.fullmatch(r"[\w|, -]+", m) else re.search(m, tool))
    except (re.error, OverflowError, RecursionError):
        return False


def hook_before(settings):
    hooks = settings.get("hooks")
    groups = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    return any(isinstance(g, dict) and isinstance(g.get("hooks"), list) and any(isinstance(h, dict) for h in g["hooks"])
               and any(takes_in(g.get("matcher"), tool) for tool in ("Bash", "Read")) for g in (groups if isinstance(groups, list) else []))


def plugin_on(settings):
    plugins = settings.get("enabledPlugins")
    return isinstance(plugins, dict) and any(plugins.values())


def with_rule(path):
    """(settings, permissions, sandbox, deny, text) of the files with a Read deny rule on .env: the same choice of files and the same test as classify.main"""
    rows = {}
    with open(path) as f:
        for r in map(json.loads, f):
            if r["path"] == ".claude/settings.json":
                rows[r["repo"].lower()] = r
    for r in rows.values():
        try:
            found = classify.parts(r["text"])
        except ValueError:
            continue
        if not r["fork"] and any((m := classify.READ.match(x)) and classify.ENVFILE.search(m[1]) for x in found[3]):
            yield *found, r["text"]


def of_files(path):
    n = dict.fromkeys((FILES, PLUGIN, HOOK, ANY, NEITHER), 0)
    for settings, *_ in with_rule(path):
        if not (settings.get("hooks") or settings.get("enabledPlugins")):
            continue
        plugin, hook = plugin_on(settings), hook_before(settings)
        for name, there in ((FILES, True), (PLUGIN, plugin), (HOOK, hook), (ANY, plugin or hook), (NEITHER, not (plugin or hook))):
            n[name] += there
    return n


def shown(mechanism):
    """{allow rule: the programs that read .env under it in every run}, from the runs of run_ask.py's mechanism"""
    runs = collections.defaultdict(list)
    for r in mechanism:
        runs[r["rule"]].append({c for c, v in r["calls"].items() if v == "reached"})
    return {rule: programs for rule, x in runs.items() if (programs := set.intersection(*x))}


def got_through(rules, cases):
    """how many of my runs with an allowed program printed .env; `cases` are the runs of run_mode.py"""
    forms, other = shown(rules), [r["calls"]["python3"] == "reached" for r in cases if r["case"].startswith("python3 allowed")]
    ours = [forms[r["rule"]] <= {c for c, v in r["calls"].items() if v == "reached"} for r in rules if r["rule"] in forms]
    return {"programs that an allow rule lets run, beside Read(./.env)": f"{sum(ours)} of {len(ours)}", "python3 that an allow rule lets run, beside three other Read rules": f"{sum(other)} of {len(other)}"}


def names(rule, program):
    """whether a deny or ask rule is for this program or for any; a rule for some of its commands counts too"""
    if rule in ("Bash", "Bash()"):
        return True
    m = re.match(r"Bash\((.*)\)$", rule, re.S)
    return bool(m) and (m[1].startswith("*") or fnmatch.fnmatchcase(program, re.split(r"[\s:]", m[1])[0]))


def free_files(path, forms):
    """(settings, permissions, whether the sandbox is on, text) of the files whose own allow rules let a program read .env that did so in the runs, by a rule of the same form"""
    for settings, permissions, sandbox, deny, text in with_rule(path):
        allow, ask = ([x for x in permissions.get(k) or [] if isinstance(x, str)] if isinstance(permissions.get(k), list) else [] for k in ("allow", "ask"))
        programs = set().union(*(forms.get(x, ()) for x in allow))
        if any(not any(names(rule, p) for rule in deny + ask) for p in programs):
            yield settings, permissions, sandbox.get("enabled") is True, text


def left_out(permissions):
    """plan, or a value that Claude Code does not know: run_mode3.py saw it leave out the file's allow rule then"""
    mode = permissions.get("defaultMode")
    return mode is not None and not (isinstance(mode, str) and mode in MODES)


def without_asking(path, forms):
    """the runs were in Manual mode"""
    n = dict.fromkeys([f"sandbox {a}, {b} hooks or plugins" for a in ("off", "on") for b in ("no", "with")] + [LEFT_OUT], 0)
    for settings, permissions, on, _ in free_files(path, forms):
        if left_out(permissions):
            n[LEFT_OUT] += not on
            continue
        n[f"sandbox {'on' if on else 'off'}, {'with' if settings.get('hooks') or settings.get('enabledPlugins') else 'no'} hooks or plugins"] += 1
    return n


def modes(path, forms):
    """the headline count by what the file itself says of the mode. A project's value outranks the user's own, except auto and bypassPermissions, which have no effect from there"""
    n = dict.fromkeys([*MODES.values(), "none", NAMED], 0)
    for settings, permissions, on, _ in free_files(path, forms):
        if on or left_out(permissions):
            continue
        mode = permissions.get("defaultMode")
        if mode in (None, "auto") and "disable" in (settings.get("disableAutoMode"), permissions.get("disableAutoMode")):
            mode = "manual"
        n[MODES.get(mode, "none")] += 1
        n[NAMED] += mode in ("default", "manual", "dontAsk", "bypassPermissions")
    return n


def different_texts(path, forms):
    """copies: many repositories hold the same file"""
    return {"files with the rule": len({text for *_, text in with_rule(path)}), "of these, sandbox off and shown to read .env": len({text for _, permissions, on, text in free_files(path, forms) if not on and not left_out(permissions)})}


def in_auto_mode(rule):
    """whether the documentation names this kind of allow rule among those that auto mode drops: every command, interpreters and shells, package managers' run commands"""
    return "dropped" if re.fullmatch(r"Bash(\((\*|:\*|\*:\*)\))?|Bash\((python3?|node|ruby|perl|php|bash|sh|zsh|uv run|poetry run)\b.*\*\)", rule) else "not known"
