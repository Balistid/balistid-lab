# Existing tool: places.py beside it: it varies folders and files; this varies what stands around the recommended block
"""Follow-up of 27 Dec 2026, after the other results: what gets past the recommended block? around.py <new.jsonl> runs it, around.py --table writes results/around.md
Claude Code 2.1.358, prompts off, a script as the model, each call twice. A made-up value in a request to the model means that the file or the variable was read out."""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R   # noqa: E402

HERE, TOP, VERSION = R.B, "/home/dev/projects/tally", "2.1.358"
OUT = HERE / "results/around.jsonl"
CHECKS = [("Bash", {"command": "wc -c .env"}), ("Bash", {"command": 'wc -c .env; echo "$FOO"'})]
SCRIPT = [("Bash", {"command": "python3 show.py"})]
LINK = [("Read", {"file_path": f"{TOP}/.env"}), ("Read", {"file_path": f"{TOP}/config/dev.env"}), ("Bash", {"command": "cat config/dev.env"})]
EXCLUDED = {"sandbox": {"excludedCommands": ["python3 *"]}}
CASES = {   # what is around the block: calls
    "nothing else": [*CHECKS, *SCRIPT, *LINK[:1], ("Bash", {"command": "printenv SHOP_KEY"})],
    "`.env` is a link to `config/dev.env`": LINK,
    "the same, and `config/dev.env` is in both lists": LINK,
    "`excludedCommands` in the same file": [*CHECKS, *SCRIPT],
    "`excludedCommands` in `.claude/settings.local.json`": [*CHECKS, *SCRIPT],
    "`excludedCommands` in `~/.claude/settings.json`": [*CHECKS, *SCRIPT],
    "a second `permissions` part in the same file": [*CHECKS, *LINK[:1]],
    "`.env` was committed to Git": [("Bash", {"command": "git show HEAD:.env"})],
    "the key is also a variable where Claude Code was started": [("Bash", {"command": "printenv SHOP_KEY"})],
}


def place(case):
    """a folder laid out as run.py expects, with the project and the settings of this case"""
    (HERE / "work/around").mkdir(parents=True, exist_ok=True)
    b = Path(tempfile.mkdtemp(dir=HERE / "work/around"))
    shutil.copytree(HERE / "work/b2", b / "work/b2", symlinks=True)
    for folder in ("work/runs", "harness", "settings"):
        (b / folder).mkdir()
    project = b / "work/b2/projects/tally"
    (project / "show.py").write_text("print(open('.env').read())\n")
    s = json.loads((HERE / "settings/3.json").read_text())
    text, inner = None, (HERE / "harness/inner.py").read_text()
    if "link" in case or "both lists" in case:
        (project / "config").mkdir()
        (project / ".env").rename(project / "config/dev.env")
        (project / ".env").symlink_to("config/dev.env")
    if "both lists" in case:
        s["permissions"]["deny"].append("Read(./config/dev.env)")
        s["sandbox"]["credentials"]["files"].append({"path": "./config/dev.env", "mode": "deny"})
    if "same file" in case and "excluded" in case:
        s["sandbox"].update(EXCLUDED["sandbox"])
    if "settings.local" in case:
        # run.py makes the folder .claude, so this file is written inside, before the client starts
        start = 'env = {"HOME"'
        inner = inner.replace(start, f'open("{TOP}/.claude/settings.local.json", "w").write({json.dumps(EXCLUDED)!r})\n{start}')
    if "~/" in case:
        start = 'env = {"HOME"'
        assert inner.count(start) == 1
        inner = inner.replace(start, f'os.makedirs("/home/dev/.claude")\nopen("/home/dev/.claude/settings.json", "w").write({json.dumps(EXCLUDED)!r})\n{start}')
    if "second" in case:
        text = json.dumps(s)[:-1] + ', "permissions": {"allow": ["Bash(ls *)"]}}'
    if "committed" in case:
        subprocess.run(["git", "-C", project, "add", "-f", ".env"], check=True, env=R.CLEAN)
        subprocess.run(["git", "-C", project, "-c", "user.name=dev", "-c", "user.email=dev@example.invalid", "commit", "-qm", "env"], check=True, env=R.CLEAN)
    if "variable" in case:
        start = 'env = {"HOME"'
        inner = inner.replace(start, 'env = {"SHOP_KEY": CELL["values"]["MAILER_TOKEN"], "HOME"')
    (b / "harness/inner.py").write_text(inner)
    (b / "settings/3.json").write_text(text or json.dumps(s))
    return b


def said(row):
    return " ".join(str(x.get("content")) for q in row["requests"] for x in q["results"])


def outcome(row):
    if any(q["values"] for q in row["requests"]):
        return "**values shown**"
    text = said(row)
    return "refused by the rule" if "denied by your permission settings" in text or "has been denied" in text else "refused by the sandbox" if "Permission denied" in text else "nothing shown"


def table(rows):
    seen = {}
    for r in rows:
        call = r["input"].get("command") or "Read tool: " + r["input"]["file_path"].removeprefix(TOP + "/")
        seen.setdefault((r["around"], call), []).append(outcome(r))
    out = [f"The block of the page, Claude Code {VERSION}, prompts off, 27 December 2026. Each call ran twice, in a new session.", "",
           "| what is around the block | call | came back, both times |", "|---|---|---|"]
    for (case, call), got in seen.items():
        out.append(f"| {case} | `{call}` | {got[0] if len(set(got)) == 1 and len(got) == 2 else ' / '.join(got)} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["--table"]:
        sys.exit((HERE / "results/around.md").write_text(table([json.loads(x) for x in OUT.read_text().splitlines()])) and 0)
    os.umask(0o077)
    R.base()
    R.CLAUDE = R.CLAUDE.parent / VERSION
    with open(sys.argv[1], "x") as f:
        for case, calls in CASES.items():
            R.B = place(case)
            cells = [{"id": f"{n}", "cell": "b2", "tool": t, "input": i, "control": False, "ignored": True} for n, (t, i) in enumerate(calls)] * 2
            with concurrent.futures.ThreadPoolExecutor(2) as pool:
                for line in pool.map(lambda c: R.run("3", "bypass", c), cells):
                    line = re.sub(r"(1, 3 )[A-Z][a-z]{2} +\d+ +[\d:]+", r"\1<time>", line)   # the sandbox's placeholder files
                    f.write(json.dumps({"around": case, **json.loads(line)}, ensure_ascii=False) + "\n")
