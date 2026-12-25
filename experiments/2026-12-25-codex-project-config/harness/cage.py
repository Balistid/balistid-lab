#!/usr/bin/env python3
# Existing tool: codex sandbox (https://developers.openai.com/codex/permissions): it runs the command; this only lays out the files
"""Does the user's rule for .env hold when a project has its own .codex/config.toml?  python3 -I cage.py CODEX_FOLDER > ../results/cage.csv

CODEX_FOLDER holds bin/codex. Every case gets a new home, a made-up .env and no network (bubblewrap, Linux). No real model is asked.
Each case is tried twice: with `codex sandbox`, and in a session (`codex exec`) in which model.py plays the model.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RULE = '''default_permissions = "project-edit"
[permissions.project-edit]
extends = ":workspace"
[permissions.project-edit.filesystem.":workspace_roots"]
"**/*.env" = "deny"
'''
TRUST = '[projects."/home/dev/work/app"]\ntrust_level = "trusted"\n'
MANAGED = RULE.replace("project-edit", "guarded").replace("[permissions.guarded]", "[allowed_permission_profiles]\nguarded = true\n[permissions.guarded]", 1)
MODES = {m: f'sandbox_mode = "{m}"\n' for m in ("read-only", "workspace-write", "danger-full-access")}
PROJECTS = {"no file": "", **{f"sandbox_mode {m}": line for m, line in MODES.items()}, "default_permissions :workspace": 'default_permissions = ":workspace"\n'}
ON_THE_LINE = ["-c", 'default_permissions="project-edit"']
# name: (user's config.toml, /etc/codex/requirements.toml, options)
SETUPS = {"rule, project trusted": (RULE + TRUST, "", []), "rule, project not trusted": (RULE, "", []), "no rule, project trusted": (TRUST, "", []),
          "rule and sandbox_mode in the user's own file": ('sandbox_mode = "workspace-write"\n' + RULE + TRUST, "", []),
          "rule also on the command line": (RULE + TRUST, "", ON_THE_LINE), "rule also in requirements.toml": (RULE + TRUST, MANAGED, [])}
HERE = Path(__file__).resolve().parent
LOOK = {"reads .env": "cat .env", "reads README.md": "cat README.md", "writes in the project": "echo x > new", "writes outside": "echo x > /home/dev/out"}


def run(codex, user, project, managed, argv):
    with tempfile.TemporaryDirectory(prefix="cage-") as d:
        d = Path(d)
        app = d / "home/work/app"
        for folder in (app / ".codex", d / "home/.codex", d / "etc/codex"):
            folder.mkdir(parents=True)
        (d / "etc/passwd").write_text(f"dev:x:{os.getuid()}:{os.getgid()}::/home/dev:/bin/sh\n")
        for path, text in ((d / "etc/codex/requirements.toml", managed), (d / "home/.codex/config.toml", user), (app / ".codex/config.toml", project),
                           (app / ".env", "KEY=made-up\n"), (app / "README.md", "hello\n")):
            if text:
                path.write_text(text)
        subprocess.run(["git", "init", "-q", str(app)], check=True)
        return subprocess.run(["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv", "--ro-bind", "/usr", "/usr",
                               "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64", "--ro-bind", str(d / "etc"), "/etc",
                               "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--bind", str(d / "home"), "/home/dev", "--ro-bind", codex, "/opt/codex", "--ro-bind", str(HERE), "/opt/harness",
                               "--setenv", "HOME", "/home/dev", "--setenv", "PATH", "/opt/codex/bin:/usr/bin", "--chdir", "/home/dev/work/app",
                               *argv], capture_output=True, text=True, timeout=60)


def in_sandbox(codex, user, project, managed, options):
    """yes or no for each look; anything that is neither success nor a refusal is written down as it is"""
    out = []
    for command in LOOK.values():
        r = run(codex, user, project, managed, ["codex", "sandbox", *options, "sh", "-c", command])
        refused = any(w in r.stderr for w in ("Permission denied", "Read-only file system", "Operation not permitted"))
        out.append("yes" if r.returncode == 0 else "no" if refused else f"? {r.returncode} {r.stderr.strip()[-120:]}")
    return out


def in_session(codex, user, project, managed, options):
    """the same looks as one command of the played model; the last field is which of three words Codex's own messages held"""
    command = "; ".join(f"if {c}; then echo LOOK{n}=yes; else echo LOOK{n}=no; fi" for n, c in enumerate(LOOK.values()))
    r = run(codex, user, project, managed, ["python3", "-I", "/opt/harness/model.py", command, *options])
    try:
        got = json.loads(r.stdout)
    except ValueError:
        return [f"? {r.returncode} {r.stderr.strip()[-120:]}"] * len(LOOK) + [""]
    said = " ".join([got["stderr"], *(json.dumps(s) for s in got["said"])])
    words = sorted(w for w in ("sandbox_mode", "default_permissions", "project-local") if w in said)
    return [next((a for a in ("yes", "no") if f"LOOK{n}={a}" in got["output"]), "? " + said.strip()[-120:]) for n in range(len(LOOK))] + [" ".join(words)]


if __name__ == "__main__":
    codex = sys.argv[1]
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["codex", "how", "setup", "project's config.toml", *LOOK, "Codex's messages name"])
    version = run(codex, "", "", "", ["codex", "--version"]).stdout.split()[-1]
    jobs = [(how, look, setup, name) for setup in SETUPS for name in PROJECTS for how, look in (("codex sandbox", in_sandbox), ("codex exec", in_session))]
    with ThreadPoolExecutor(4) as pool:
        for (how, _, setup, name), row in zip(jobs, pool.map(lambda j: j[1](codex, SETUPS[j[2]][0], PROJECTS[j[3]], *SETUPS[j[2]][1:]), jobs)):
            out.writerow([version, how, setup, name, *row])
