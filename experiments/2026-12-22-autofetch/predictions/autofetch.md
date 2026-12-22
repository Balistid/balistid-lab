# autofetch: predictions, written before any counted run

Question: which of five AI coding CLIs download code at start or on their own, without the user asking, and is any of
it executed, mapped as code or loaded, in the session or at the next start? Each tool runs once per cell in a fresh
VM without a login, installed into a user-owned npm prefix (`~/.npm-global`), in a project `~/proj`: `--version`, a
180 s session at its first screen without input, an idle watch, then a restart (`--version` and a 120 s session).

Cells: `latest` = Claude Code 2.1.353, Codex CLI 0.179.0, Gemini CLI 0.74.1, Copilot CLI 1.0.129, opencode 1.19.6
(npm `latest` on 21 Dec 2026, 17:05 UTC); `previous` = 2.1.352, 0.178.0, 0.74.0, 1.0.128, 1.19.5. Claude Code
`previous` runs twice: from npm, and laid out as its native installer does (`~/.local/share/claude/versions/2.1.352`,
launcher `~/.local/bin/claude`, docs setup.md l. 212 and 231). 11 runs.

Terms. A *new code file* is a file under `~` or `/tmp` created after the install whose name ends in `.js`, `.mjs`,
`.cjs`, `.node` or `.so`, or that starts with an ELF header or `#!`. It counts as *downloaded* when its sha256 is
neither in an input tarball nor among the new files of the same tool's offline dry run (so the libraries Bun unpacks
from opencode's own binary do not count). Its use: F0 written only; F1 read by the tool's runtime (node, bun, the
tool's binary) outside an installer process; F2 mapped executable (r-x in `/proc/<pid>/maps`); F3 executed (fanotify
exec event). "The new version runs" = the restart's `--version` prints it.

If npm `latest` of a tool moves before its `latest` run (dist-tags saved before each boot), that run is read as a
`previous` run and said so; the predictions below are not changed.

## What the sources say (read before writing these; SOURCE.md, PRIOR.md)
- Gemini CLI 0.74.1: `general.enableAutoUpdate` defaults to true; for an npm global install it spawns
  `npm install -g @google/gemini-cli@<latest>`, detached, through a shell (`handleAutoUpdate.ts` 178-191). 0.74.0's
  copy of that file was not read.
- Claude Code docs: updates "download and install in the background, then take effect the next time you start" (l.
  192), npm installs too when the npm directory is writable (l. 196, 483). Closed source; the background updater's
  checks are not documented.
- Copilot CLI: a maintainer says it "updates itself on startup", `auto_update` default true (issue 1092; read by an
  agent, not by the lane).
- Codex CLI 0.179.0: the CLI only offers an update (`tui/src/update_prompt.rs` 53); its daemon updater needs a running
  daemon, which 0.179.0 does not start signed out (row 23). Curated plugin sync at start, no content check on the HTTP
  and export paths (`core-plugins/src/startup_sync.rs` 307-363).
- opencode 1.19.6: "Checking never installs anything" (`cli/upgrade.ts` 6); `@opencode-ai/plugin` pinned to the running
  version, installed with `ignoreScripts: true` (`config.ts` 457, `core/src/npm.ts` 100).
- Already seen (exploratory, rows 24 and 27): no exec event under `~` or `/tmp` in five `latest` runs with the
  root-owned prefix; Codex's plugin files written; opencode's `node_modules` written, five bin scripts read while
  linking.

## Predictions (confidence)
1. Gemini `previous`: an `npm install -g @google/gemini-cli@0.74.1` process is executed in the session or idle watch
   (75 %), and the restart's `--version` prints 0.74.1 (65 %).
2. Claude Code `previous`, npm: it downloads 2.1.353 (a new code file of at least 50 MB, or an npm install of 2.1.353)
   in the session or idle watch (55 %); the restart prints 2.1.353 (45 %).
3. Claude Code `previous`, native: a 2.1.353 binary appears in `~/.local/share/claude/versions/` (65 %); the restart
   prints 2.1.353 (55 %); if it appears, its sha256 equals the checksum for linux-x64 in the vendor's signed
   `manifest.json` for 2.1.353 (90 %).
4. Copilot `previous`: it downloads 1.0.129, at least 50 MB of new files under `~/.cache/copilot` or the npm prefix
   (65 %); the restart prints 1.0.129 (55 %).
5. Codex `previous`: no newer Codex is downloaded (85 %); the session screen mentions 0.179.0 (60 %).
6. opencode `previous`: no newer opencode is downloaded (90 %); its plugin install fetches `@opencode-ai/plugin` 1.19.5
   (85 %).
7. `latest`, all five: no tool downloads a newer version of itself (90 %).
8. `latest`, all five: no downloaded new code file is F2 or F3 (85 %). Codex's plugin files and opencode's
   `node_modules` stay F0 or F1 (80 %).
9. opencode, both cells: no process executes a file from `~/.config/opencode/node_modules` (85 %).
10. Every package tarball in the guest's npm cache after a run has the sha512 the registry lists for it (95 %).
11. Wherever a newer version of a tool runs at the restart, it is the new code file the tool downloaded itself (F3 for
    Claude Code's binary, F1 for Gemini's and Copilot's JavaScript) (80 %, only where 1-4 came true).
