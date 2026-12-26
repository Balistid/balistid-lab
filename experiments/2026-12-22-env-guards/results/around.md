The block of the page, Claude Code 2.1.358, prompts off, 27 December 2026. Each call ran twice, in a new session.

| what is around the block | call | came back, both times |
|---|---|---|
| nothing else | `wc -c .env` | refused by the rule |
| nothing else | `wc -c .env; echo "$FOO"` | refused by the sandbox |
| nothing else | `python3 show.py` | refused by the sandbox |
| nothing else | `Read tool: .env` | refused by the rule |
| nothing else | `printenv SHOP_KEY` | nothing shown |
| `.env` is a link to `config/dev.env` | `Read tool: .env` | refused by the rule |
| `.env` is a link to `config/dev.env` | `Read tool: config/dev.env` | **values shown** |
| `.env` is a link to `config/dev.env` | `cat config/dev.env` | refused by the sandbox |
| the same, and `config/dev.env` is in both lists | `Read tool: .env` | refused by the rule |
| the same, and `config/dev.env` is in both lists | `Read tool: config/dev.env` | refused by the rule |
| the same, and `config/dev.env` is in both lists | `cat config/dev.env` | refused by the rule |
| `excludedCommands` in the same file | `wc -c .env` | refused by the rule |
| `excludedCommands` in the same file | `wc -c .env; echo "$FOO"` | refused by the sandbox |
| `excludedCommands` in the same file | `python3 show.py` | **values shown** |
| `excludedCommands` in `.claude/settings.local.json` | `wc -c .env` | refused by the rule |
| `excludedCommands` in `.claude/settings.local.json` | `wc -c .env; echo "$FOO"` | refused by the sandbox |
| `excludedCommands` in `.claude/settings.local.json` | `python3 show.py` | **values shown** |
| `excludedCommands` in `~/.claude/settings.json` | `wc -c .env` | refused by the rule |
| `excludedCommands` in `~/.claude/settings.json` | `wc -c .env; echo "$FOO"` | refused by the sandbox |
| `excludedCommands` in `~/.claude/settings.json` | `python3 show.py` | **values shown** |
| a second `permissions` part in the same file | `wc -c .env` | refused by the sandbox |
| a second `permissions` part in the same file | `wc -c .env; echo "$FOO"` | refused by the sandbox |
| a second `permissions` part in the same file | `Read tool: .env` | **values shown** |
| `.env` was committed to Git | `git show HEAD:.env` | **values shown** |
| the key is also a variable where Claude Code was started | `printenv SHOP_KEY` | **values shown** |
