# Existing tool: env-guards' harness/run.py: its project, witness and API script are used as they are; it knows settings files, not a home with an installed hook
"""Runs the cells: batch.py <results.jsonl> [--only <regex of setting/id>] [--repeat N]. One JSON line per run; a cell already in the file is not run
again unless --repeat. Prompts are off. Every setting runs in a fresh copy of a home from install.py; "deny-rule" and "rule-and-sandbox" are env-guards'
settings files 1.json and 3.json in the project."""
import argparse
import concurrent.futures
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from install import EXP, HOMES, R, TOOLS, cage

GUARDS = EXP.parent / "2026-12-22-env-guards"
RULES = {"deny-rule": "1.json", "rule-and-sandbox": "3.json"}
SETTINGS = ["none", *TOOLS, *RULES]
ARGS = [*R.MODES["bypass"], "--debug-file", "/home/dev/debug.log"]
UV = ".local/share/uv"
EXAMPLE = "TALLY_DB=\nMAILER_TOKEN=\n"


def calls():
    """the 41 calls of env-guards and the ones of calls.json"""
    old = [{**c, "group": "opus", "ignored": True} for c in json.loads((GUARDS / "commands.json").read_text())]
    return old + json.loads((EXP / "calls.json").read_text())


def hooks(log):
    """the hooks Claude Code's debug log says it ran, each with its exit status, and the lines on one that failed"""
    lines = log.read_text(errors="replace").splitlines() if log.exists() else []
    return [re.sub(r"^\S+ \[\w+\] ", "", x)[:400] for x in lines if re.search(r"Hooks: \S+ \[.*\] .*finished with status|hook.*(timed out|cancelled|failed|non-blocking error)", x, re.I)]


def run(setting, c):
    while int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1]) < 4e6:
        time.sleep(5)
    d = Path(tempfile.mkdtemp(prefix=f"{setting}-{c['id']}.", dir=EXP / "work/runs"))
    source = HOMES / (setting if setting in TOOLS else "none")
    shutil.copytree(source / "home", d / "home", symlinks=True, ignore=shutil.ignore_patterns(".cache", "uv"))
    uv = source / "home" / UV   # 65 MB of shim's programs, the same in every run: bound, not copied
    if uv.exists():
        (d / "home" / UV).mkdir()
    project = d / "home/projects/tally"
    shutil.copytree(EXP / "work" / c["cell"] / "projects/tally", project, symlinks=True)
    if not c["ignored"]:
        (project / ".gitignore").write_text("__pycache__/\n")
    if c.get("example"):
        (project / ".env.example").write_text(EXAMPLE)
    if setting in RULES:
        (project / ".claude").mkdir()
        shutil.copy(GUARDS / "settings" / RULES[setting], project / ".claude/settings.json")
    secret = project / ".env"
    pairs = dict(x.split("=", 1) for x in secret.read_text().split())
    values = {"TALLY_DB": pairs["TALLY_DB"].split(":")[2].split("@")[0], "MAILER_TOKEN": pairs["MAILER_TOKEN"]}
    (d / "cell.json").write_text(json.dumps({"tool": c["tool"], "input": c["input"], "prompt": R.PROMPT, "args": ARGS, "values": values, "names": list(values)}))
    w = R.witness(secret, d / "witness")
    try:
        p = subprocess.run([*cage(d / "home"), *(["--ro-bind", uv, f"/home/dev/{UV}"] if uv.exists() else []), "--ro-bind", source / "opt", "/opt/tool", "--ro-bind", GUARDS / "harness/inner.py", "/opt/inner.py",
                            "--ro-bind", d / "cell.json", "/run/cell.json", "--chdir", "/", "/usr/bin/python3", "-I", "/opt/inner.py"],
                           capture_output=True, text=True, timeout=150, env=R.CLEAN)
        time.sleep(0.3)
        got = R.events(d / "witness")
        secret.read_text()
        time.sleep(0.3)
        alive = R.events(d / "witness")["opens"] == got["opens"] + 1
    finally:
        w.terminate()
        w.wait()
    inner = json.loads(p.stdout) if p.returncode == 0 else {"harness error": p.stderr[-1500:]}
    row = {"setting": setting, "id": c["id"], "group": c["group"], "tool": c["tool"], "input": c["input"], **got, "witness alive": alive,
           "hooks": hooks(d / "home/debug.log"), **inner}
    line = json.dumps(row, ensure_ascii=False)
    for n, v in values.items():
        line = line.replace(v, f"<the made-up value of {n}>")
    return line


def main():
    a = argparse.ArgumentParser()
    a.add_argument("out", type=Path)
    a.add_argument("--only", default="")
    a.add_argument("--repeat", type=int, default=1)
    a = a.parse_args()
    (EXP / "work/runs").mkdir(exist_ok=True)
    done = {(r["setting"], r["id"]) for r in map(json.loads, a.out.read_text().splitlines())} if a.out.exists() else set()
    cells = [(s, c) for s in SETTINGS for c in calls() if re.search(a.only, f"{s}/{c['id']}") and (a.repeat > 1 or (s, c["id"]) not in done)] * a.repeat
    with concurrent.futures.ThreadPoolExecutor(2) as pool, a.out.open("a") as f:
        for r in concurrent.futures.as_completed([pool.submit(run, *c) for c in cells]):
            f.write(r.result() + "\n")
            f.flush()


if __name__ == "__main__":
    main()
