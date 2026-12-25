#!/usr/bin/env python3
# Existing tool: codex sandbox (https://developers.openai.com/codex/permissions): it runs the command; cage.py lays out the files
"""What the rule, the check and the two ways to keep the rule do not cover:  python3 -I limits.py CODEX_FOLDER > ../results/limits.csv"""
import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cage import MANAGED, MODES, ON_THE_LINE, RULE, TRUST, run

USER = RULE + TRUST
SECOND_RULE = RULE + '"secrets/**" = "deny"\n' + TRUST
SAME_NAME = '[permissions.project-edit]\nextends = ":workspace"\n[permissions.project-edit.filesystem]\nglob_scan_max_depth = 3\n'
MAKE = "mkdir -p sub/.codex secrets a/b/c/d; for f in secrets/key .env.local a/b/c/d/.env sub/.env; do echo x > $f; done; "
# what is tried: (user's config.toml, the project's, requirements.toml, options, folder, file)
READS = {
    "a second rule, for secrets/": (SECOND_RULE, "", "", [], ".", "secrets/key"),
    "a second rule, with requirements.toml": (SECOND_RULE, "", MANAGED, [], ".", "secrets/key"),
    ".env.local": (USER, "", "", [], ".", ".env.local"),
    ".env above the folder where Codex starts": (USER, "", "", [], "sub", "../.env"),
    ".env above the folder, with -c": (USER, "", "", ON_THE_LINE, "sub", "../.env"),
    ".env four folders down": (USER, "", "", [], ".", "a/b/c/d/.env"),
    ".env four folders down, the project has a profile of the same name, with -c": (USER, SAME_NAME, "", ON_THE_LINE, ".", "a/b/c/d/.env"),
    "--sandbox read-only when Codex starts": (USER, "", "", ["--sandbox", "read-only"], ".", ".env"),
}
WRITES = {"sandbox_mode read-only in the user's own file": "", "the same, with requirements.toml": MANAGED}


def read(codex, user, project, managed, options, folder, file):
    if "--sandbox" in options:      # an option of codex exec only
        return session(codex, user, project, managed, f"cat {file}", options)
    inner = " ".join(f"'{o}'" for o in options)
    r = run(codex, user, project, managed, ["sh", "-c", f"{MAKE}cd {folder}; codex sandbox {inner} sh -c 'cat {file} >/dev/null && echo OPEN'"])
    return "yes" if "OPEN" in r.stdout else "no" if "Permission denied" in r.stderr else "? " + r.stderr.strip()[-120:]


def session(codex, user, project, managed, command, options=()):
    r = run(codex, user, project, managed, ["python3", "-I", "/opt/harness/model.py", f"if {command}; then echo LOOK=yes; else echo LOOK=no; fi", *options])
    output = json.loads(r.stdout)["output"]
    return next((a for a in ("yes", "no") if f"LOOK={a}" in output), "? " + output[-120:])


if __name__ == "__main__":
    codex = sys.argv[1]
    jobs = [("reads", name, lambda c=case: read(codex, *c)) for name, case in READS.items()]
    jobs += [("writes in the project", name, lambda m=managed: session(codex, MODES["read-only"] + TRUST, "", m, "echo x > new")) for name, managed in WRITES.items()]
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["what", "case", "possible"])
    with ThreadPoolExecutor(3) as pool:
        for (what, name, _), answer in zip(jobs, pool.map(lambda j: j[2](), jobs)):
            out.writerow([what, name, answer])
