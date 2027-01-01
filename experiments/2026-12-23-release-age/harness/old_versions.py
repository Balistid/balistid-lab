# Existing tool: run.py in this folder (https://github.com/Balistid/balistid-lab/tree/main/experiments/2026-12-23-release-age/harness): it tests current versions, this one old ones
"""Do old versions of pnpm, Yarn and Bun obey their own release-age setting? old_versions.py > ../results/old-versions.tsv

Needs Linux, bubblewrap, node and npm. Every case is a fresh project that wants the newest electron, with a gate of 7 days, in a box without your home folder. Only the lockfile is written, nothing is installed. "young" means that the lockfile names a version published less than 7 days ago. On a day when electron has no such version, the script stops."""
import concurrent.futures
import datetime
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

PNPM = {"pnpm-workspace.yaml": "packages: []\nminimumReleaseAge: 10080\n"}
YARN = {".yarnrc.yml": "enableTelemetry: false\nenableImmutableInstalls: false\nnpmMinimalAgeGate: 10080\n"}
BUN = {"bunfig.toml": "[install]\nminimumReleaseAge = 604800\n"}
STOP = {"engines": {"pnpm": ">=10.16.0"}}
CASES = [  # package with the tool, settings, more lines for package.json
    ("pnpm@9.15.9", PNPM, {}), ("pnpm@10.15.1", PNPM, {}), ("pnpm@10.16.0", PNPM, {}), ("pnpm@10.34.10", PNPM, {}),
    *((t, PNPM, {"packageManager": p}) for t in ("pnpm@10.34.10", "pnpm@11.29.2", "pnpm@12.31.0", "corepack@0.37.0") for p in ("pnpm@10.15.1", "pnpm@10.34.10")),
    ("pnpm@9.15.9", PNPM, STOP), ("pnpm@10.15.1", PNPM, STOP), ("pnpm@10.16.0", PNPM, STOP),
    *((t, PNPM, {"packageManager": "pnpm@10.15.1", **STOP}) for t in ("pnpm@10.34.10", "pnpm@12.31.0", "corepack@0.37.0")),
    ("@yarnpkg/cli-dist@4.9.4", YARN, {}), ("@yarnpkg/cli-dist@4.10.3", YARN, {}),
    ("@oven/bun-linux-x64@1.2.23", BUN, {}), ("@oven/bun-linux-x64@1.3.0", BUN, {}),
]
BOX = """bwrap --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --ro-bind /etc/ssl /etc/ssl --ro-bind-try /etc/ca-certificates /etc/ca-certificates
 --ro-bind /etc/resolv.conf /etc/resolv.conf --ro-bind /etc/passwd /etc/passwd --proc /proc --dev /dev --tmpfs /tmp --chdir /w --unshare-all --share-net --die-with-parent --clearenv
 --setenv PATH /usr/bin --setenv HOME /tmp/home --setenv COREPACK_ENABLE_DOWNLOAD_PROMPT 0""".split()


def command(tool):
    name, _, _ = tool.rpartition("@")
    bin_ = f"/t/node_modules/{name}/"
    if name == "@oven/bun-linux-x64":
        return [bin_ + "bin/bun", "install", "--lockfile-only"]
    if name == "@yarnpkg/cli-dist":
        return ["node", bin_ + "bin/yarn.js", "install", "--mode=update-lockfile"]
    file = "dist/pnpm.js" if name == "corepack" else "bin/pnpm.mjs" if tool > "pnpm@11" and not tool.startswith("pnpm@9") else "bin/pnpm.cjs"
    return ["node", bin_ + file, "install", "--lockfile-only", "--ignore-scripts"]


def get(tool, folder):
    subprocess.run(["npm", "install", "--prefix", folder, "--cache", f"{folder}/cache", "--userconfig", f"{folder}/none", "--min-release-age=0", "--no-audit", "--no-fund", "--ignore-scripts", "--silent", tool], check=True)


def run(case, tools, young):
    tool, settings, more = case
    with tempfile.TemporaryDirectory() as w:
        Path(w, "package.json").write_text(json.dumps({"name": "t", "version": "1.0.0", "dependencies": {"electron": "*"}, **more}))
        for file, text in settings.items():
            Path(w, file).write_text(text)
        r = subprocess.run([*BOX, "--ro-bind", tools[tool], "/t", "--bind", w, "/w", *command(tool)], capture_output=True, text=True, timeout=120)
        lock = "".join(p.read_text() for n in ("pnpm-lock.yaml", "yarn.lock", "bun.lock") if (p := Path(w, n)).is_file())
    found = re.search(r"electron@(?:npm:)?(\d+\.\d+\.\d+)", lock) or re.search(r'"electron@npm:\*":\n  version: (\S+)', lock)
    said = re.search(r"ERR_PNPM_\w+|Usage Error: .*?: \w+", r.stdout + r.stderr)
    result = "stops" if r.returncode else "no version found" if not found else "young" if found[1] in young else "old"
    return "\t".join((tool, more.get("packageManager", ""), "yes" if "engines" in more else "", result, said[0] if said else ""))


def main():
    times = json.load(urllib.request.urlopen("https://registry.npmjs.org/electron", timeout=60))
    limit = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).isoformat()
    young = {v for v, t in times["time"].items() if t > limit}
    if times["dist-tags"]["latest"] not in young:
        sys.exit("the newest electron is older than 7 days today, try again after its next release")
    with tempfile.TemporaryDirectory() as t, concurrent.futures.ThreadPoolExecutor(3) as pool:
        tools = {tool: f"{t}/{i}" for i, tool in enumerate(sorted({c[0] for c in CASES}))}
        for folder in tools.values():
            Path(folder).mkdir()
        list(pool.map(get, tools, tools.values()))
        print("tool\tpackageManager\tengines.pnpm >=10.16.0\tresult\tmessage")
        for line in pool.map(lambda c: run(c, tools, young), CASES):
            print(line, flush=True)


if __name__ == "__main__":
    main()
