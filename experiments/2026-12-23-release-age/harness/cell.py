# Existing tool: none found (searched GitHub and the web for a command-by-command test of release-age settings, 2026-12-23)
"""One cell, inside the box that run.py builds: cell.py TOOL@VERSION COMMAND GATE. The last line of the output is the result as JSON."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import registry

full, command, gate = sys.argv[1:]
tool = full.split("@")[0]
HOME, PROJECT, BIN = Path("/home/dev/h"), Path("/home/dev/p"), Path("/home/dev/bin")
NODE = "/dl/node/node-v24.24.0-linux-x64/bin/node"
ADD = {"npm": "npm install", "pnpm": "pnpm add", "yarn": "yarn add", "bun": "bun add"}[tool]
STEPS = {
    "install": [f"{tool} install"],
    "add": [f"{ADD} mixed"],
    "update": [{"yarn": "yarn up -R mixed"}.get(tool, f"{tool} update")],
    "frozen": [{"npm": "npm ci", "pnpm": "pnpm install --frozen-lockfile", "yarn": "yarn install --immutable", "bun": "bun ci"}[tool]],
    "locked": [f"{tool} install"],   # a plain install, the lockfile has the young version
    "once": [{"npm": "npx -y tool", "pnpm": "pnpm dlx tool", "yarn": "yarn dlx tool", "bun": "bunx tool"}[tool]],
    "once-cached": [{"npm": "npx -y tool", "pnpm": "pnpm dlx tool", "yarn": "yarn dlx tool", "bun": "bunx tool"}[tool]],
    "global": [f"{ADD} -g tool"],
    "audit-fix": [f"{tool} audit --fix", "pnpm install --no-frozen-lockfile"] if tool == "pnpm" else [f"{tool} audit fix"],
    "config-get": ["npm config get min-release-age"],
}[command]
FILES = {"npm": (".npmrc", ".npmrc", "min-release-age=7\n"),   # in the project, in the home, 7 days in the tool's unit
         "pnpm": ("pnpm-workspace.yaml", ".config/pnpm/config.yaml", "minimumReleaseAge: 10080\n"),
         "yarn": (".yarnrc.yml", ".yarnrc.yml", 'npmMinimalAgeGate: "7d"\n'),
         "bun": ("bunfig.toml", ".bunfig.toml", "[install]\nminimumReleaseAge = 604800\n")}[tool]
FLAG = {"npm": "--min-release-age=7", "pnpm": "--config.minimum-release-age=10080", "bun": "--minimum-release-age=604800"}.get(tool)
ENV = {"HOME": str(HOME), "PATH": f"{BIN}:{HOME}/npm-global/bin:{HOME}/pnpm-home/bin:{os.path.dirname(NODE)}:/usr/bin",
       "PNPM_HOME": f"{HOME}/pnpm-home", "YARN_NPM_REGISTRY_SERVER": registry.URL, "YARN_UNSAFE_HTTP_WHITELIST": "127.0.0.1",
       "YARN_NODE_LINKER": "node-modules", "YARN_ENABLE_TELEMETRY": "0"}
if tool == "npm":
    ENV |= {"npm_config_prefix": f"{HOME}/npm-global", "npm_config_update_notifier": "false"}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as file:
        file.write(text)


def run(line, env=ENV):
    r = subprocess.run(line.split(), cwd=PROJECT, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    print(f"$ {line}\n{r.stdout}{r.stderr}[exit {r.returncode}]")
    return r.returncode, r.stdout + r.stderr


def ran():
    path = Path("/home/dev/ran.txt")
    return path.read_text().split()[-1] if path.exists() else None


for name in ("npm", "npx", "yarn", "pnpm", "bun", "bunx"):
    target = {"npm": "package/bin/npm-cli.js", "npx": "package/bin/npx-cli.js", "yarn": "package/bin/yarn.js",
              "pnpm": "package/pnpm"}.get(name, "bun-linux-x64/bun")
    BIN.mkdir(parents=True, exist_ok=True)
    if tool in ("npm", "yarn"):
        (BIN / name).write_text(f'#!/bin/sh\nexec {NODE} /dl/{full}/{target} "$@"\n')
        (BIN / name).chmod(0o755)
    else:
        (BIN / name).symlink_to(f"/dl/{full}/{target}")
for place in ("npm-global/bin", "pnpm-home/bin"):
    (HOME / place).mkdir(parents=True)
write(HOME / ".npmrc", f"registry={registry.URL}/\n")
registry.start()

# before the gate is set: the project, and what the command starts from
write(PROJECT / "package.json", json.dumps({"name": "p", "version": "1.0.0",
                                            "dependencies": {"mixed": "^1.0.0"} if command in ("install", "update", "frozen", "locked", "audit-fix") else {}}))
if command in ("update", "frozen", "locked", "audit-fix"):
    registry.SHOWN["young"] = command in ("frozen", "locked")   # update and audit fix start from the old version, these two from a lockfile with the young one
    assert run(f"{tool} install")[0] == 0
    shutil.rmtree(PROJECT / "node_modules")
    for cache in (".npm", ".cache", ".bun", ".yarn", ".local"):
        shutil.rmtree(HOME / cache, ignore_errors=True)
if command == "once-cached":
    assert run(STEPS[0])[0] == 0 and ran() == "1.1.0"
    os.remove("/home/dev/ran.txt")
registry.SHOWN.update(young=True, advisory=command == "audit-fix")

if gate == "project":
    write(PROJECT / FILES[0], "\n" + FILES[2])
elif gate == "user":
    write(HOME / FILES[1], FILES[2])
elif gate == "npm-line":   # the line for npm, in a project of another tool
    write(PROJECT / ".npmrc", "min-release-age=7\n")
elif gate == "command":
    ENV |= {"YARN_NPM_MINIMAL_AGE_GATE": "7d"} if tool == "yarn" else {}
said, codes = "", []
for step in STEPS:
    if gate == "command" and FLAG:
        words = step.split()
        at = 1 if tool in ("npm", "pnpm") or words[0] == "bunx" else 3 if words[1] == "audit" else 2
        step = " ".join(words[:at] + [FLAG] + words[at:])
    code, out = run(step)
    codes.append(code)
    said += out
if command == "config-get":   # what npm says the setting is; nothing is installed
    print(json.dumps({"answer": said.splitlines()[0], "exit": max(codes)}))
    sys.exit()
if command == "global":
    run("tool")
if command in ("once", "once-cached", "global"):
    version = ran()
else:
    r = subprocess.run([NODE, "-p", "require('mixed/package.json').version"], cwd=PROJECT, capture_output=True, text=True)
    version = r.stdout.strip() or None
line = next((x.strip() for x in said.splitlines() if re.search(r"(?i)release.?age|minimal.?age|age.?gate|release-age|quarantin", x)), "")
print(json.dumps({"version": version, "exit": max(codes), "said": line[:200]}))
