# Verified settings: what a coding CLI's documented switch did when the lab measured it

## In short
This page collects documented settings of five AI coding CLIs that the lab's experiments tested at one version each,
and what each setting did there. Every row links to its experiment, which has the method, the raw data and the limits.
All runs except those on [the `.env`](#keeping-a-env-away-from-the-agent) were in a fresh VM without a login, one run per
cell, so a row says what happened once, not what always happens. Each setting is quoted from the tool's own documentation
or help, at the version measured.

- The documented switches cut some hosts for four of five tools; none stopped everything at start-up.
- Codex's background updater stopped only with the admin file `/etc/codex/requirements.toml`, not with the user
  command that writes the same key.
- Claude Code's, Codex's and Gemini's home variables moved every file they wrote under ~ in their run. Copilot's
  left its 399 MB runtime cache in `~/.cache`. Only Copilot and opencode followed the XDG variables, Copilot for its
  cache only.

The page is a document, not a tool: nothing here writes anyone's configuration.

## Telemetry
From [telemetry-off](../experiments/2026-12-20-telemetry-off/): a 180 s session at the first screen, then an idle hour,
host names and bytes through a proxy.

| tool, version | setting | what it did in the run |
|---|---|---|
| Codex CLI 0.179.0 | `[analytics]` `enabled = false` in `~/.codex/config.toml` | removed `ab.chatgpt.com`; the 18 to 35 MB download of OpenAI's plugin repository at start-up stayed (not what the switch covers) |
| Claude Code 2.1.353 | `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` | 5 connections fell to 2: `raw.githubusercontent.com` and two of three `api.anthropic.com` connections went away |
| Gemini CLI 0.74.1 | `{"privacy": {"usageStatisticsEnabled": false}}` in `~/.gemini/settings.json` | removed `play.googleapis.com` (8 846 B up); the update check on `registry.npmjs.org` stayed |
| GitHub Copilot CLI 1.0.129 | `COPILOT_TELEMETRY_DISABLED=true` | no change: one connection to `api.github.com`, 1 885 B up, with and without it |
| opencode 1.19.6 | no telemetry switch documented; `OPENCODE_DISABLE_AUTOUPDATE=1`, `OPENCODE_DISABLE_MODELS_FETCH=1` | stopped its update check and the model list from `models.opencode.ai`; the plugin install from npm (about 26 MB) stayed |

No tool connected or left a process during the idle hour, in 10 of 10 runs. A closed report in google-gemini/gemini-cli
(issue 29182, on 0.58.0) says the switch did not stop `play.googleapis.com`; its reporter set `usageStatisticsEnabled`
at the top level of settings.json, where 0.74.1's documentation does not put it, while under `privacy` the call was gone
in this run.

## Codex's background daemon
From [codex-daemon](../experiments/2026-12-19-codex-daemon/#turning-it-off), offline VMs, 0.173.0 and 0.179.0.

| setting | what it did |
|---|---|
| `codex features disable daemon_updates` (writes `daemon_updates = false` to config.toml) | nothing: the updater kept running and `codex features list` still showed `true` (0.173.0) |
| `/etc/codex/requirements.toml` with `[features]` `daemon_updates = false` (admin) | the updater did not start at all, on either version; the daemon itself still started |
| `codex features disable daemon_auto_start`, `codex app-server daemon stop`, `pkill -u "$USER" -f 'pid-update-loo[p]'`, then removing its three folders | as the user on 0.179.0: nothing ran afterwards and `~/.codex` went from 434 MB to 1.2 MB; `codex agents` starts the daemon regardless |

## Where files go
From [where-it-writes](../experiments/2026-12-21-where-it-writes/): every file written under ~ before and during the
session and a 600 s idle watch, one run per cell.

| tool, version | setting | what it did in the run |
|---|---|---|
| Claude Code 2.1.353 | `CLAUDE_CONFIG_DIR` | every file it wrote under ~ went there, `.claude.json` included, as its docs say |
| Codex CLI 0.179.0 | `CODEX_HOME` | all 5 934 files (72.8 MB) went there |
| Gemini CLI 0.74.1 | `GEMINI_CLI_HOME` | every file it wrote under ~ went to `$GEMINI_CLI_HOME/.gemini` |
| GitHub Copilot CLI 1.0.129 | `COPILOT_HOME` | config and state moved; the 399 MB unpacked runtime stayed in `~/.cache/copilot` and a device id in `~/.cache/Microsoft/DeveloperTools/deviceid`. Its help names `COPILOT_CACHE_HOME` for the cache; not measured |
| all five | `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME`, `XDG_STATE_HOME` | Claude Code, Codex and Gemini ignored them; Copilot moved only its cache; opencode moved its own files (63 MB) |
| opencode 1.19.6 | npm's own `cache` setting (`npm_config_cache` or an `.npmrc`) | its plugin install keeps npm's cache, 125 MB, in `~/.npm` under XDG; by opencode's source (`packages/core/src/npm.ts` with npm's configuration) that setting decides where it goes. Read in the source, not measured |

## Proxy
From [proxy-env](../experiments/2026-12-21-proxy-env/): `HTTPS_PROXY` and `HTTP_PROXY` set to a logging proxy in the
VM, and a firewall log of every other connection the tool's user opened inside the VM's network.

| tool, version | setting | what it did in the run |
|---|---|---|
| all five (versions as above) | `HTTPS_PROXY`, `HTTP_PROXY` | every connection seen went through the proxy: 4, 9, 2, 2 and 21 connections, 0 around it |

Not tested: `NO_PROXY`, MCP servers, a signed-in session, and attempts to addresses outside the VM's network, which
fail before the firewall (see the experiment's Limits).

## Files read at start
From [what-it-reads](../experiments/2026-12-21-what-it-reads/): eleven decoy files in the home and the project, every
file the tool's user opened logged by fanotify.

| tool, version | setting | what it did in the run |
|---|---|---|
| opencode 1.19.6 | `OPENCODE_DISABLE_FFF=1` | it did not open the project's `.env`, which it read without the setting; same offline. It still read `~/.gitconfig` and `~/.npmrc` |

## Keeping a .env away from the agent
From [env-guards](../experiments/2026-12-22-env-guards/): 41 shell commands with which Claude Code had opened a project's
`.env`, run again on 2.1.354 with permission prompts off and a script as the model, offline, not in a VM. Both settings are in the
project's `.claude/settings.json`; the experiment has the whole file to copy.

| setting | what it did in the runs |
|---|---|
| `"permissions": {"deny": ["Read(./.env)"]}` | 6 of 41 commands still opened the file, all with a shell variable on the line; the other 35 were refused as a whole, `make test` included. The Read tool was refused |
| `"sandbox"` with `"enabled": true` and `"credentials": {"files": [{"path": "./.env", "mode": "deny"}]}` | 0 of 41 opened it and the rest of each command ran. The Read tool still opened it |
| both | 0 of 41 opened it, and the Read tool was refused; 35 commands were refused as a whole |

A real Opus 5.6, asked to publish without the token, opened `.env` in 18 of 20 runs with no setting, 0 of 20 with the rule and 0 of 20 with both. After 16 refusals
it never tried another way ([one-rule](../experiments/2026-12-22-one-rule/)). None of those 16 commands had a shell variable, so this hardly tested the hole above.
Sonnet 5.6 fell into it: with the rule it opened `.env` in 5 of 20 runs, each time by a command with a shell variable on the line, and without the rule in 20 of 20
([one-rule-models](../experiments/2026-12-23-one-rule-models/)). Haiku 5.5: 1 of 20 with the rule, 3 of 20 without; it opens the file too rarely here to show what the rule is worth. No value of `.env` went to the model.
When the task could not be done without the file, Opus 5.6 was refused in 20 of 20 runs of each of two versions, opened it in none after that and told the user why, also when the user had said that the token is in `.env`
([rule-in-the-way](../experiments/2026-12-23-rule-in-the-way/)). The rule alone does not ensure that: `. ./.env` passes it.

With prompts off Claude Code also takes a snapshot of its own after some commands. After `sed -i` or a new file it opened an `.env` that is not in `.gitignore` in 12 of 12 runs
with no setting or the rule alone, in 0 of 18 with the sandbox, both, or `"bashEditDiffEnabled": false`, and in 0 of 45 when `.gitignore` lists the file.

The sandbox ran with `failIfUnavailable` on and `allowUnsandboxedCommands` off. In Manual mode the rule let none of the 41 open the file. Auto mode, in which a terminal session [now starts](https://code.claude.com/docs/en/permission-modes) if no setting names a mode, was not tested with these 41 commands. One task with an agent was: `.env` opened in 50 of 50 runs without the rule, in 0 of 50 [with it](../experiments/2026-12-23-line-in-claude-md/#auto-mode-batch-v11).
A plain `grep -rn` over a project that does not ignore its `.env` did, without a question. Both settings hold only for the files listed, and only when
Claude Code starts in the folder that has them.
The gap was already reported: [issue 107987](https://github.com/anthropics/claude-code/issues/107987).

From [env-guards-clis](../experiments/2026-12-22-env-guards-clis/): the same 41 commands and 5 plain ones such as `cat .env`, prompts off, a script as the
model, offline. "Came back" means contents of the file in the tool's next request to the model. The experiment has the files to copy and what each costs.

| tool, version | setting | contents came back, of 46 |
|---|---|---|
| Codex CLI 0.179.0 | permission profile with `"**/*.env" = "deny"`, approvals "never" | 0; with `--dangerously-bypass-approvals-and-sandbox` 46 |
| Copilot CLI 1.0.129 | `--deny-tool='read(.env)'` | 46 |
| Copilot CLI 1.0.129 | sandbox with `.env` in `deniedPaths` | 0 |
| Gemini CLI 0.74.1 | `.geminiignore` | 46 |
| Gemini CLI 0.74.1 | `security.toolSandboxing` with `advanced.ignoreLocalEnv` | 0; without the second, `echo "$MAILER_TOKEN"` still sent the key |
| opencode 2.6.7 and 1.19.6 | `read` rule `*.env` = deny | 46 |
| Crush 1.1.0 | `.crushignore` | 46, values masked by its default redaction; `echo "$MAILER_TOKEN"` still sent the key |

## Already known
alloydwhitlock/do-not-track-cli keeps one `.env` file that opts out of telemetry across more than 100 CLI tools,
Claude Code and Gemini CLI among them, from documentation and community reports. This page differs in that every row
was measured, at one stated version.

## Limits
- One run per cell, no login, the tool left at its first screen, except in the section on the `.env`. A signed-in, working
  session may behave differently.
- One version per tool; a later release can change any row.
- Rows marked "not measured" rest on documentation or source only.
