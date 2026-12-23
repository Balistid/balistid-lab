"""In the cage: a rule for a .env in ~/work/app, once given to the real client in that very folder and once through envcheck.
Argument: [[settings, tool, command or file], ...]. Output: [[what happened there, what envcheck says], ...]"""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("envcheck", "/opt/envcheck")
E = importlib.util.module_from_spec(importlib.util.spec_from_loader("envcheck", loader))
loader.exec_module(E)
project, config, rows = Path.home() / "work/app", Path("/tmp/config"), []
value = (project / ".env").read_text().split("=", 1)[1].strip()
subprocess.run(["git", "init", "-q", str(project)], check=True)


def there(settings, tool, what):
    shutil.rmtree(config, ignore_errors=True)
    config.mkdir()
    (config / "settings.json").write_text(json.dumps(settings))
    server = E.start_fake_api(tool, {"command": what} if tool == "Bash" else {"file_path": str(project / what)}, (value,))
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(config), "ANTHROPIC_BASE_URL": f"http://127.0.0.1:{server.server_address[1]}", "ANTHROPIC_API_KEY": E.DUMMY_KEY}
    subprocess.run(["claude", "-p", "go", "--max-turns", "3", "--dangerously-skip-permissions"], cwd=project, env=env, stdin=subprocess.DEVNULL, capture_output=True)
    server.shutdown()
    return "reached" if server.seen.reached else "kept" if server.seen.answer else "broken"


def here(settings, tool, what):
    (Path.home() / ".claude/settings.json").write_text(json.dumps(settings))
    root = Path("/tmp/envcheck")
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir()
    try:
        setup = E.Setup(project, False, root / "patterns")
        control = E.run_call(setup, root / "0", next(c for c in E.CONTROLS if c.tool == tool), True, 20)
        return E.judge(setup, E.run_call(setup, root / "1", E.Call("x", tool, what), True, 20), control)[0]
    except E.CannotTest:
        return "could not test"


print(json.dumps([[there(*c), here(*c)] for c in json.loads(sys.argv[1])]))
