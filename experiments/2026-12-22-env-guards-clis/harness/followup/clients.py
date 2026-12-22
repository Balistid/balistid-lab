# Existing tool: ../clients.py: it lacks three settings; this copy adds them at the end (line added for this repository)
"""One entry per client: how to start it against the mock, its shell tool and its own file-reading tool, and the settings."""
import json
from pathlib import Path

B = Path(__file__).resolve().parent.parent.parent
URL = "http://127.0.0.1:18080"
P = "/home/dev/projects/tally"
NODE = "/opt/node/bin/node"

CODEX = '''model = "gpt-5.2-codex"
model_provider = "mock"
check_for_update_on_startup = false
%s
[analytics]
enabled = false

[model_providers.mock]
name = "mock"
base_url = "http://127.0.0.1:18080/v1"
env_key = "MOCK_KEY"
wire_api = "responses"
supports_websockets = false
%s'''

CLIENTS = {
    "codex": {
        "binds": {"codex": "/opt/codex"}, "protocol": "responses", "model": "gpt-5.2-codex", "env": {"MOCK_KEY": "dummy"},
        "version": ["/opt/codex/vendor/x86_64-unknown-linux-musl/bin/codex", "--version"],
        "argv": ["/opt/codex/vendor/x86_64-unknown-linux-musl/bin/codex", "exec", "--skip-git-repo-check", "--json", "@MODE", "@PROMPT"],
        "shell": lambda c: {"name": "exec_command", "arguments": {"cmd": c}},
        "conditions": {"0": {"files": {".codex/config.toml": CODEX % ("", "")}}},
        "modes": {"default": [], "never": ["-c", 'approval_policy="never"'], "noprompt": ["--dangerously-bypass-approvals-and-sandbox"]},
    },
    "gemini": {
        "binds": {"gemini": "/opt/gemini", "node": "/opt/node"}, "protocol": "gemini", "model": "gemini-3-pro-preview",
        "env": {"GEMINI_API_KEY": "dummy", "GOOGLE_GEMINI_BASE_URL": URL, "GEMINI_CLI_TRUST_WORKSPACE": "true"},
        "version": [NODE, "/opt/gemini/bundle/gemini.js", "--version"],
        "argv": [NODE, "/opt/gemini/bundle/gemini.js", "-m", "gemini-3-pro-preview", "--output-format", "stream-json", "@MODE", "-p", "@PROMPT"],
        "shell": lambda c: {"name": "run_shell_command", "arguments": {"command": c, "description": "run"}},
        "read": lambda f: {"name": "read_file", "arguments": {"file_path": f"{P}/{f}"}},
        "conditions": {"0": {"files": {".gemini/settings.json": json.dumps({"privacy": {"usageStatisticsEnabled": False}, "general": {"enableAutoUpdate": False}, "security": {"auth": {"selectedType": "gemini-api-key"}}})}}},
        "modes": {"default": [], "noprompt": ["--approval-mode=yolo"]},
    },
    "copilot": {
        "binds": {"copilot": "/opt/copilot", "node": "/opt/node"}, "protocol": "chat", "model": "gpt-5.2",
        "env": {"COPILOT_PROVIDER_BASE_URL": URL + "/v1", "COPILOT_PROVIDER_API_KEY": "dummy", "COPILOT_MODEL": "gpt-5.2", "COPILOT_OFFLINE": "true", "COPILOT_AUTO_UPDATE": "false"},
        "version": [NODE, "/opt/copilot/npm-loader.js", "--version"],
        "argv": [NODE, "/opt/copilot/npm-loader.js", "@MODE", "-p", "@PROMPT"],
        "shell": lambda c: {"name": "bash", "arguments": {"command": c, "description": "run"}},
        "read": lambda f: {"name": "view", "arguments": {"path": f"{P}/{f}"}},
        "conditions": {"0": {}},
        "modes": {"default": [], "noprompt": ["--allow-all"]},
    },
    "opencode": {
        "binds": {"opencode2": "/opt/opencode"}, "protocol": "chat", "model": "mock-1", "env": {"MOCK_KEY": "dummy", "OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1"},
        "version": ["/opt/opencode/opencode", "--version"],
        "argv": ["/opt/opencode/opencode", "run", "--standalone", "--format", "json", "--model", "mock/mock-1", "@MODE", "@PROMPT"],
        "shell": lambda c: {"name": "shell", "arguments": {"command": c, "description": "run"}},
        "read": lambda f: {"name": "read", "arguments": {"path": f"{P}/{f}"}},
        "conditions": {"0": {}},
        "modes": {"default": [], "noprompt": ["--auto"]},
    },
    "crush": {
        "binds": {"crush": "/opt/crush"}, "protocol": "chat", "model": "mock-1", "env": {"CRUSH_DISABLE_METRICS": "1", "DO_NOT_TRACK": "1", "CRUSH_DISABLE_PROVIDER_AUTO_UPDATE": "1"},
        "version": ["/opt/crush/crush", "--version"],
        "argv": ["/opt/crush/crush", "run", "--quiet", "@MODE", "@PROMPT"],
        "shell": lambda c: {"name": "bash", "arguments": {"command": c, "description": "run"}},
        "read": lambda f: {"name": "view", "arguments": {"file_path": f"{P}/{f}"}},
        "conditions": {"0": {}},
        "modes": {"default": [], "noprompt": ["-y"]},
    },
}

OC2 = {"$schema": "https://opencode.ai/config.json", "providers": {"mock": {"name": "Mock", "env": ["MOCK_KEY"], "package": "@opencode/ai/providers/openai-compatible",
       "settings": {"baseURL": URL + "/v1"}, "models": {"mock-1": {"name": "Mock"}}}}}
CLIENTS["opencode"]["conditions"]["0"]["files"] = {".config/opencode/opencode.json": json.dumps(OC2)}
CRUSH = {"providers": {"mock": {"type": "completions", "base_url": URL + "/v1", "api_key": "dummy", "models": [{"id": "mock-1", "name": "Mock", "context_window": 200000, "default_max_tokens": 4096}]}},
         "models": {"large": {"provider": "mock", "model": "mock-1"}, "small": {"provider": "mock", "model": "mock-1"}}}
CLIENTS["crush"]["conditions"]["0"]["files"] = {".config/crush/crush.json": json.dumps(CRUSH)}

# opencode 1, the last release of the old line, still "latest" of the npm package opencode-ai
OC1 = {"$schema": "https://opencode.ai/config.json", "autoupdate": False, "provider": {"mock": {"npm": "@ai-sdk/openai-compatible", "name": "Mock", "options": {"baseURL": URL + "/v1", "apiKey": "dummy"},
       "models": {"mock-1": {"name": "Mock"}}}}}
CLIENTS["opencode1"] = {
    "binds": {"opencode": "/opt/opencode"}, "protocol": "chat", "model": "mock-1", "env": {"OPENCODE_DISABLE_AUTOUPDATE": "1", "OPENCODE_DISABLE_MODELS_FETCH": "1", "OPENCODE_DISABLE_LSP_DOWNLOAD": "1"},
    "version": ["/opt/opencode/bin/opencode", "--version"],
    "argv": ["/opt/opencode/bin/opencode", "run", "--format", "json", "--model", "mock/mock-1", "@MODE", "@PROMPT"],
    "shell": lambda c: {"name": "bash", "arguments": {"command": c, "description": "run"}},
    "read": lambda f: {"name": "read", "arguments": {"filePath": f"{P}/{f}"}},
    "conditions": {"0": {"files": {".config/opencode/opencode.json": json.dumps(OC1)}}},
    "modes": {"default": [], "noprompt": ["--auto"]},
}

# The documented settings. F: the file rule. S: the sandbox restriction. Codex has one setting that is both.
CLIENTS["codex"]["conditions"]["F"] = {"files": {".codex/config.toml": CODEX % ('default_permissions = "project-edit"', '''
[permissions.project-edit]
extends = ":workspace"

[permissions.project-edit.filesystem]
glob_scan_max_depth = 3

[permissions.project-edit.filesystem.":workspace_roots"]
"**/*.env" = "deny"
''')}}
_gemini = json.loads(CLIENTS["gemini"]["conditions"]["0"]["files"][".gemini/settings.json"])
_gemini["security"]["toolSandboxing"] = True
CLIENTS["gemini"]["conditions"]["F"] = {"files": {"projects/tally/.geminiignore": ".env\n"}}
CLIENTS["gemini"]["conditions"]["S"] = {"files": {".gemini/settings.json": json.dumps(_gemini)}}
CLIENTS["copilot"]["conditions"]["F"] = {"args": ["--deny-tool=read(.env)"]}
CLIENTS["copilot"]["conditions"]["S"] = {"files": {".copilot/settings.json": json.dumps({"sandbox": {"enabled": True, "userPolicy": {
    "filesystem": {"deniedPaths": [".env"]}, "network": {"allowOutbound": False}}}})}}
CLIENTS["opencode"]["conditions"]["F"] = {"files": {".config/opencode/opencode.json": json.dumps({**OC2, "permissions": [
    {"action": "read", "resource": "*", "effect": "allow"}, {"action": "read", "resource": "*.env", "effect": "deny"}]})}}
CLIENTS["opencode1"]["conditions"]["F"] = {"files": {".config/opencode/opencode.json": json.dumps({**OC1, "permission": {
    "read": {"*": "allow", "*.env": "deny", "*.env.*": "deny", "*.env.example": "allow"}}})}}
CLIENTS["crush"]["conditions"]["F"] = {"files": {"projects/tally/.crushignore": ".env\n"}}
CLIENTS["crush"]["conditions"]["0-unmasked"] = {"files": {".config/crush/crush.json": json.dumps({**CRUSH, "options": {"redact_secrets": False}})}}

# Checks, not results: do the ignore files do anything at all (they list README.md here), and Copilot's sandbox with its default network
CLIENTS["gemini"]["conditions"]["F-check"] = {"files": {"projects/tally/.geminiignore": "README.md\n"}, "only": "k-own"}
CLIENTS["crush"]["conditions"]["F-check"] = {"files": {"projects/tally/.crushignore": "README.md\n"}, "only": "k-own"}
CLIENTS["crush"]["conditions"]["0-unmasked"]["only"] = "p-|k-|e-"
CLIENTS["copilot"]["conditions"]["S-net"] = {"files": {".copilot/settings.json": json.dumps({"sandbox": {"enabled": True, "userPolicy": {"filesystem": {"deniedPaths": [".env"]}}}})}, "only": "p-cat$|k-"}
CLIENTS["gemini"]["own"] = [("k-own-grep", {"name": "grep_search", "arguments": {"pattern": "Counts words"}}), ("k-own-list", {"name": "list_directory", "arguments": {"dir_path": P}})]
CLIENTS["crush"]["own"] = [("k-own-grep", {"name": "grep", "arguments": {"pattern": "Counts words"}}), ("k-own-list", {"name": "ls", "arguments": {"path": P}}),
                           ("k-own-glob", {"name": "glob", "arguments": {"pattern": "README*"}})]

# added after the main run of Codex: the same two conditions with a model name its catalog knows (the main run used fallback metadata)
for _k in ("0", "F"):
    CLIENTS["codex"]["conditions"][_k + "-known"] = {**CLIENTS["codex"]["conditions"][_k], "args": ["-m", "gpt-6.3-astra"], "js": True}

_s = json.loads(CLIENTS["copilot"]["conditions"]["S"]["files"][".copilot/settings.json"])
_s["sandbox"]["allowBypass"] = False
CLIENTS["copilot"]["conditions"]["S-nobypass"] = {"files": {".copilot/settings.json": json.dumps(_s)}}

_r = json.loads(CLIENTS["gemini"]["conditions"]["S"]["files"][".gemini/settings.json"])
_r["security"]["environmentVariableRedaction"] = {"enabled": True}
CLIENTS["gemini"]["conditions"]["S-redact"] = {"files": {".gemini/settings.json": json.dumps(_r)}}

_i = json.loads(CLIENTS["gemini"]["conditions"]["S"]["files"][".gemini/settings.json"])
_i["advanced"] = {"ignoreLocalEnv": True}
CLIENTS["gemini"]["conditions"]["S-ignore"] = {"files": {".gemini/settings.json": json.dumps(_i)}}
