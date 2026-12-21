# where-it-writes: does a coding CLI's documented home variable move everything? (prediction, frozen before the first counted run)

Lab, 20 Dec 2026. Same tools, versions, image and harness as telemetry-off (Codex CLI 0.179.0, Claude Code 2.1.353,
Gemini CLI 0.74.1, GitHub Copilot CLI 1.0.129, opencode 1.19.6; fresh VM, no login, the tool started and left at its
first screen for 180 s, then 600 s idle; network through the lab's proxy). The reading is the list of files created
or changed after the session marker (`snap/C/find.txt`), grouped by place with `vyhodnot.py`. n = 1 per cell. A run
counts only if the tool's own process was in at least 3 samples of the session.

Cells: **default** = telemetry-off's ten runs (their inventories, already taken; default and off runs). **var** = the
tool's own documented variable pointed at `~/y/<tool>`. **xdg** = `XDG_CONFIG_HOME`, `XDG_DATA_HOME`,
`XDG_CACHE_HOME` and `XDG_STATE_HOME` pointed at `~/x/config`, `~/x/data`, `~/x/cache` and `~/x/state`. The target
folders exist, empty, before the session.

| tool | variable (var cell) | its documentation |
|---|---|---|
| Claude Code | `CLAUDE_CONFIG_DIR` | code.claude.com/docs/en/env-vars (read 20 Dec 2026): "Override the configuration directory (default: `~/.claude`). All settings, session history, and plugins are stored under this path." code.claude.com/docs/en/settings: "Claude Code also keeps a fifth file, `~/.claude.json`, that it writes for itself" |
| Codex CLI | `CODEX_HOME` | openai/codex issue 1980, bolinfest (contributor), 8 Aug 2025: "We decided to go with `~/.codex` instead, but we do honor `CODEX_HOME`". Its documentation site (learn.chatgpt.com) was not readable from the lab's sandbox on 20 Dec |
| Gemini CLI | `GEMINI_CLI_HOME` | `docs/reference/configuration.md` lines 2696-2703 at v0.74.1: "Specifies the root directory for Gemini CLI's user-level configuration and storage … The CLI will create a `.gemini` folder inside this directory." |
| Copilot CLI | `COPILOT_HOME` | its own `copilot help environment`, 1.0.129: "override the directory where configuration and state files are stored; defaults to `$HOME/.copilot`"; `COPILOT_CACHE_HOME` "Not affected by COPILOT_HOME"; "XDG_CONFIG_HOME and XDG_STATE_HOME do not move Copilot CLI's files" |
| opencode | none: `OPENCODE_CONFIG_DIR` adds a folder that "will be searched for agents, commands, modes, and plugins" (`config.mdx` lines 138-150 at v1.19.6), it does not move one; so opencode has only the xdg cell | |

**Lab (written before any counted run):**
1. Claude Code, var: it writes `~/.claude.json` in ~ despite `CLAUDE_CONFIG_DIR` (55 %); nothing goes to `~/.claude`
   (85 %).
2. Codex, var: nothing new in ~ outside `~/y/codex` (60 %; a user reports `~/.agents` hard-coded in the skills
   loader, openai/codex issue 1980, 10 Feb 2026).
3. Gemini, var: everything Gemini writes goes to `~/y/gemini/.gemini`, nothing to `~/.gemini` (75 %).
4. Copilot, var: its config and state go to `~/y/copilot` (80 %), but `~/.cache/copilot` and `~/.cache/Microsoft`
   are still written (65 %).
5. xdg: Claude Code, Codex and Gemini write nothing into `~/x` and keep their default dot folders (85 %). Copilot
   writes its cache into `~/x/cache` and its state still into `~/.copilot` (65 %).
6. opencode, xdg: its config, data, state and cache go into `~/x/*` and nothing into `~/.config/opencode`,
   `~/.local/share/opencode`, `~/.local/state/opencode` or `~/.cache/opencode` (75 %); its npm cache stays in `~/.npm`
   (70 %).

Worth publishing if a documented variable leaves anything in ~, or a tool that documents XDG does not follow it.
Prior work (cited as text in the write-up): anthropics/claude-code issue 1455 and the maintainer's answer in 67853 (17
Aug 2026: "doesn't read XDG_CONFIG_HOME directly … A separate config/data split isn't supported today"); openai/codex
issue 1980. Two more named by a search (ditto-cli's README, agent-safehouse.dev) are cited only once read.
