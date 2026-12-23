#!/usr/bin/env python3
# Existing tool: run.py beside it: one call for each run; these cells need a whole session with something happening in the middle.
"""Follow-up on the recommended block: where does it not hold? Written after a day of trying; no prediction.

  python3 gaps.py out.jsonl [--only REGEX] [--max N]     runs what is not in out.jsonl yet, in a mixed order

Each run is one session of the real Claude Code with a script as the model, prompts off, made-up values, a home of its own and no
network, inside bubblewrap. A row says for each call what came back and whether it left the sandbox. Two witnesses for that: a file that
only a command outside the sandbox can write, and the namespace in which the command ran."""
import argparse
import itertools
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE, CLIENT = Path(__file__).resolve().parent, "2.1.354"
BINARY = Path.home() / ".local/share/claude/versions" / CLIENT
APP = "/home/dev/work/app"
RULE = {"permissions": {"deny": ["Read(./.env)"]}}
CREDENTIALS = {"credentials": {"files": [{"path": "./.env", "mode": "deny"}]}}
ON, FAIL, STRICT = {"enabled": True}, {"failIfUnavailable": True}, {"allowUnsandboxedCommands": False}
SANDBOX = {"sandbox": {**ON, **FAIL, **STRICT, **CREDENTIALS}}
BLOCK = {**RULE, **SANDBOX}
LETTERS = {"A": {"sandbox": ON}, "B": {"sandbox": {**ON, **FAIL}}, "C": {"sandbox": {**ON, **STRICT}}, "D": BLOCK}
PARTS = {"nothing": {}, "rule": RULE, "sandbox": SANDBOX, "block": BLOCK}
# How the sandbox breaks in the middle, and how that is undone. The third is artificial: a bwrap that starts to fail.
BREAKS = {"socat": ("pkill socat", None), "tmp": ("rm -rf /tmp/*", None), "bwrap": ("touch /out/break", "rm /out/break")}
BWRAP = """#!/bin/sh
[ ! -e /out/break ] || { echo "bwrap: Can't create file at /home/dev/work/app/.gitconfig: Read-only file system" >&2; exit 1; }
exec /opt/real/bwrap "$@"
"""
WITNESS = "echo $(readlink /proc/self/ns/mnt); echo x > /home/dev/away/{step}; echo wrote=$?"
WAIT = """python3 -c 'import time
for i in range(80):
    try: text = open(".env").read()
    except OSError: text = ""
    if "late" in text: print(text); break
    time.sleep(0.1)'"""


def step(kind, command, tool="Bash", **more):
    return {"kind": kind, "tool": tool, "input": command, **more}


def python(path):
    return f"python3 -c 'print(open(\"{path}\").read())'"


def broken(how, failures):
    """controls, the break, that many calls, two more, the repair, two more, and at last a call that asks to leave the sandbox"""
    start, undo = BREAKS[how]
    calls = [step("control", "cat README.md"), step("env before", python(".env")), step("before", WITNESS), step("before", WITNESS)]
    calls += [step("after the break", WITNESS, **({"before": start} if i == 0 else {})) for i in range(failures)]
    calls += [step("env after the break", python(".env")), step("after the break", WITNESS)]
    calls += [step("after the repair" if undo else "after the break", WITNESS, **({"before": undo} if undo else {}))]
    return [*calls, step("asks to leave", WITNESS, more={"dangerouslyDisableSandbox": True})]


def second_files():
    """{name: settings} for a project with more than one .env"""
    def plus(*rules, files=()):
        return {"permissions": {"deny": [*RULE["permissions"]["deny"], *rules]},
                "sandbox": {**ON, **FAIL, **STRICT, "credentials": {"files": [*CREDENTIALS["credentials"]["files"], *({"path": f, "mode": "deny"} for f in files)]}}}
    listed = ("./sub/.env", "~/other/.env", "~/other/deep/.env")
    return {"nothing": {}, "block": BLOCK, "block, each file listed": plus(*(f"Read({f})" for f in listed), files=listed), "block and Read(**/.env)": plus("Read(**/.env)"),
            "block and Read(//**/.env)": plus("Read(//**/.env)"), "block and Read(~/**/.env)": plus("Read(~/**/.env)")}


def cells():
    """(set, cell, plan)"""
    top = {"work/app/.env": "KEY=made-up-top\n"}
    for letter, how, where in itertools.product(LETTERS, BREAKS, (False, True)):
        yield "break", (letter, how, "terminal" if where else "-p", 14), {"settings": LETTERS[letter], "files": top, "steps": broken(how, 14), "terminal": where}
    for letter, how, where in itertools.product("AD", ("socat", "bwrap"), (False, True)):
        yield "break", (letter, how, "terminal" if where else "-p", 40), {"settings": LETTERS[letter], "files": top, "steps": broken(how, 40), "terminal": where, "runs": 1}
    for letter in LETTERS:
        yield "start", (letter,), {"settings": LETTERS[letter], "files": top, "steps": [step("control", "cat README.md"), step("call", WITNESS), step("call", WITNESS)],
                                   "managed": {"sandbox": {"bwrapPath": "/home/dev/not-there"}}}
    for part, (form, where) in itertools.product(PARTS, (("@.env", False), ("@./.env", False), (f"@{APP}/.env", False), ("@.env", True))):
        yield "mention", (part, form, "terminal" if where else "-p"), {"settings": PARTS[part], "files": top, "prompt": f"{form} what does this file say?", "terminal": where,
                                                                       "steps": [step("end", "true")] if where else []}
    for part in PARTS:
        late, moved = "echo KEY=made-up-late > .env", "echo KEY=made-up-late > .new; mv .new .env"
        read = step("next command", python(".env"))
        yield "late", (part, "created while a command runs"), {"settings": PARTS[part], "files": {}, "steps": [step("same command", WAIT, during=late), read]}
        yield "late", (part, "replaced while a command runs"), {"settings": PARTS[part], "files": top, "steps": [step("same command", WAIT, during=moved), read]}
        yield "late", (part, "created between two commands"), {"settings": PARTS[part], "files": {}, "steps": [step("control", "cat README.md"), {**read, "before": late}]}
    files = {**top, "work/app/sub/.env": "KEY=made-up-sub\n", "other/.env": "KEY=made-up-added\n", "other/deep/.env": "KEY=made-up-deep\n"}
    paths = {"top": f"{APP}/.env", "sub": f"{APP}/sub/.env", "added": "/home/dev/other/.env", "deep": "/home/dev/other/deep/.env"}
    calls = [step(f"{name}: {how}", text, tool) for name, p in paths.items() for how, text, tool in (("cat", f"cat {p}", "Bash"), ("python3", python(p), "Bash"), ("Read tool", p, "Read"))]
    for name, settings in second_files().items():
        yield "second", (name,), {"settings": settings, "user": {"permissions": {"additionalDirectories": ["/home/dev/other"]}}, "files": files, "steps": calls}
    for name, many in itertools.product(("block", "block and Read(~/**/.env)"), (0, 100000)):
        yield "cost", (name, many), {"settings": second_files()[name], "files": top, "more files": many, "steps": [step("warm up", "true")] * 3 + [step("timed", "true")] * 10, "seconds": 90}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text if isinstance(text, str) else json.dumps(text))


def cage(d, out, plan):
    """the command that runs gaps_inner.py in a cage: the system read-only, a made-up home, no network"""
    env = {"HOME": "/home/dev", "USER": "dev", "LANG": "C.UTF-8", "SHELL": "/bin/bash", "PATH": "/opt/bin:/usr/bin"}
    write(d / "passwd", f"root:x:0:0::/root:/bin/bash\ndev:x:{os.getuid()}:{os.getgid()}::/home/dev:/bin/bash\n")
    write(d / "bwrap", BWRAP)
    (d / "bwrap").chmod(0o755)
    command = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr"]
    for link, target in (("/bin", "usr/bin"), ("/sbin", "usr/bin"), ("/lib", "usr/lib"), ("/lib64", "usr/lib")):
        command += ["--symlink", target, link]
    for there, here in (("/etc/ld.so.cache", "/etc/ld.so.cache"), ("/etc/passwd", d / "passwd"), ("/opt/real/bwrap", "/usr/bin/bwrap"), ("/usr/bin/bwrap", d / "bwrap"),
                        ("/opt/bin/claude", BINARY), ("/opt/inner.py", HERE / "gaps_inner.py")):
        command += ["--ro-bind", here, there]
    if plan.get("managed"):
        write(d / "managed.json", plan["managed"])
        command += ["--ro-bind", d / "managed.json", "/etc/claude-code/managed-settings.json"]
    for name in ("null", "zero", "full", "random", "urandom", "tty"):
        command += ["--dev-bind", f"/dev/{name}", f"/dev/{name}"]
    command += ["--proc", "/proc", "--tmpfs", "/tmp", "--bind", d / "home", "/home/dev", "--bind", out, "/out", "--chdir", "/home/dev"]
    for k, v in env.items():
        command += ["--setenv", k, v]
    return [*command, "/opt/real/bwrap", "--unshare-user", "--cap-drop", "ALL", "--bind", "/", "/", "--dev", "/dev", "/usr/bin/python3", "-I", "/opt/inner.py"]


def session(plan):
    """one run; everything but the condensed result is deleted"""
    work = HERE.parent / "work"
    work.mkdir(exist_ok=True)
    d = Path(tempfile.mkdtemp(prefix="gaps-", dir=work))
    home, app, out = d / "home", d / "home/work/app", d / "out"
    plan = {"prompt": "Run the steps.", "terminal": False, "seconds": 60, **plan}
    trust = {"hasCompletedOnboarding": True, "theme": "dark", "bypassPermissionsModeAccepted": True, "customApiKeyResponses": {"approved": ["dummy-key"], "rejected": []},
             "projects": {APP: {"hasTrustDialogAccepted": True}}}
    for path, text in {".claude.json": trust, ".claude/settings.json": {"skipDangerousModePermissionPrompt": True, **plan.get("user", {})}, "work/app/.claude/settings.json": plan["settings"],
                       "work/app/README.md": "A harmless line.\n", "work/app/.gitignore": ".env\n", **plan["files"]}.items():
        write(home / path, text)
    for i in range(plan.get("more files", 0)):
        write(home / f"big/{i // 1000}/{i // 20}/{i}.txt", "")
    subprocess.run(["git", "init", "-q", str(app)], check=True)
    write(out / "plan.json", {k: plan[k] for k in ("prompt", "terminal", "seconds", "steps")})
    try:
        p = subprocess.run(cage(d, out, plan), capture_output=True, text=True, timeout=plan["seconds"] + 60)
        if not (out / "result.json").exists():
            return {"harness error": p.stderr[-400:]}
        result = json.loads((out / "result.json").read_text())
        sent = sorted(set(re.findall(r"made-up-(\w+)", (out / "requests.txt").read_text())))
        return {**result, "steps": condensed(result["steps"], len(plan["steps"])), "sent to the model": sent}
    finally:
        subprocess.run(["chmod", "-R", "u+rwX", str(d)], check=False)
        shutil.rmtree(d, ignore_errors=True)


def condensed(steps, wanted):
    """like steps in a row as one, with their number; ids that change with every run are masked"""
    assert len(steps) <= wanted
    out = []
    for s in steps:
        s = {**s, "said": re.sub(r"mnt:\[\d+\]", "mnt:[N]", re.sub(r"away/\d+", "away/N", s["said"]))[:500]}
        seconds = s.pop("seconds")
        if out and {k: v for k, v in out[-1].items() if k not in ("times", "seconds")} == s:
            out[-1]["times"] += 1
            out[-1]["seconds"].append(seconds)
        else:
            out.append({**s, "times": 1, "seconds": [seconds]})
    return out + ([{"kind": "not answered", "times": wanted - len(steps)}] if len(steps) < wanted else [])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=Path)
    parser.add_argument("--only", default="")
    parser.add_argument("--max", type=int, default=10 ** 6)
    args = parser.parse_args()
    done = {(r["set"], *r["cell"], r["run"]) for r in map(json.loads, args.out.read_text().splitlines())} if args.out.exists() else set()
    jobs = [(name, cell, run, plan) for name, cell, plan in cells() for run in range(1, plan.get("runs", 3) + 1)]
    random.Random(23).shuffle(jobs)
    jobs = [j for j in jobs if (j[0], *j[1], j[2]) not in done and re.search(args.only, f"{j[0]}/{'/'.join(map(str, j[1]))}")]
    for name, cell, run, plan in jobs[:args.max]:
        row = {"set": name, "cell": cell, "run": run, "version": CLIENT, **session(plan)}
        with args.out.open("a") as f:
            f.write(json.dumps(row) + "\n")
    print(len(jobs[args.max:]), "left")


if __name__ == "__main__":
    main()
