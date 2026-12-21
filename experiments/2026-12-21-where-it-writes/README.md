# where-it-writes: does a coding CLI's documented home variable move everything it writes?

## In short
I wanted to know whether the variable each AI coding CLI documents for moving its files out of ~ really moves all of
them, and whether any follows the XDG base directory variables. Each tool ran in a fresh VM without a login, started
and left at its first screen for 180 s, then idle for 600 s; I listed every file written under ~
([table](results/where-table.md)).

1. Claude Code 2.1.353: `CLAUDE_CONFIG_DIR` moved every file it wrote under ~ in this run, `.claude.json` included, as
   its docs say. With XDG it kept `~/.claude` and `~/.claude.json`.
2. Codex CLI 0.179.0: `CODEX_HOME` moved all 5 934 files (72.8 MB, the plugin sync included). XDG: still `~/.codex`.
3. Gemini CLI 0.74.1: `GEMINI_CLI_HOME` moved every file it wrote under ~ in this run. XDG: still `~/.gemini`.
4. GitHub Copilot CLI 1.0.129: `COPILOT_HOME` moved its config and state, but 216 files, 399 MB, were in
   `~/.cache/copilot` before the session began, where its help puts its cache, and a device id went to
   `~/.cache/Microsoft/DeveloperTools/deviceid`. With XDG that cache went to `XDG_CACHE_HOME`; the state stayed in
   `~/.copilot`.
5. opencode 1.19.6 documents no such variable but follows XDG for its own files (63 MB, 55.6 MB of it a plugin's
   `node_modules` in `~/x/config/opencode`). npm's cache, 125 MB from its
   plugin install, stayed in `~/.npm`.

One run per cell, no login, one day: this says what happened, not how often.
Full method, limits and raw data below.

<img src="results/where.svg" width="760" alt="A grid with a row per tool and a column for the defaults, the tool's own
variable and the XDG variables, listing the places under ~ each tool wrote to; places outside the cell's target are
orange.">

## Status
Status: **exploratory; 9 of 9 counted runs done.** Row 25 of [RESEARCH.md](../../RESEARCH.md). The prediction was
frozen by sha256 before the first counted run and reaches main with the result.

## Question
A user who does not want a tool's files in ~ has two documented levers: the tool's own variable, and for some tools
the XDG base directory variables. Does the lever move everything the tool writes in its first minutes, or does
something stay in ~?

## Prediction
[predictions/where-it-writes.md](predictions/where-it-writes.md), frozen before any counted run (`tests/` checks it
against both locks).

| # | prediction (confidence) | mark |
|---|---|---|
| 1 | Claude Code, var: `~/.claude.json` stays in ~ (55 %); nothing goes to `~/.claude` (85 %). | **not as predicted**: `.claude.json` went into `CLAUDE_CONFIG_DIR`, as Claude Code's docs say it does; the prediction went against them. Nothing in `~/.claude`: predicted |
| 2 | Codex, var: nothing new in ~ outside `~/y/codex` (60 %). | predicted; no `~/.agents` either |
| 3 | Gemini, var: everything in `~/y/gemini/.gemini`, nothing in `~/.gemini` (75 %). | predicted |
| 4 | Copilot, var: config and state in `~/y/copilot` (80 %); `~/.cache/copilot` and `~/.cache/Microsoft` still written (65 %). | predicted, both |
| 5 | xdg: Claude Code, Codex and Gemini write nothing into `~/x` and keep their dot folders (85 %). Copilot puts its cache in `~/x/cache`, its state in `~/.copilot` (65 %). | predicted, both |
| 6 | opencode, xdg: its own files go to `~/x/*`, none to its default folders (75 %); npm's cache stays in `~/.npm` (70 %). | predicted, both; it wrote no state file in its run |

## Results
Files and bytes under ~ per place, written during the session and the idle watch, and, in the new cells, before the
session ([results/where-table.md](results/where-table.md)). The defaults, from telemetry-off's runs, are in the
chart.

| tool | variable | with it | with XDG_* |
|---|---|---|---|
| Claude Code | `CLAUDE_CONFIG_DIR` | `~/y/claude`: 3 files, 1 707 618 B | `~/.claude` 2 files, `~/.claude.json` |
| Codex CLI | `CODEX_HOME` | `~/y/codex`: 5 934 files, 72 814 653 B, plus 4 from `--version` | `~/.codex`: 2 528 files, 25 156 648 B |
| Gemini CLI | `GEMINI_CLI_HOME` | `~/y/gemini/.gemini`: 7 files, plus 2 from `--version` | `~/.gemini`: 7 files |
| Copilot CLI | `COPILOT_HOME` | `~/y/copilot` 11 files, 12 019 B; `~/.cache/copilot` 216 files, 398 723 325 B (from `--version`); `~/.cache/Microsoft` 36 B | `~/x/cache` 216 files, 398 723 325 B (from `--version`), plus 2; `~/.copilot` 11 files |
| opencode | none documented | | `~/x/config` 3 660 files, `~/x/cache` 1, `~/x/data` 4 (63 277 708 B); `~/.npm` 178 files, 125 425 035 B |

- Copilot's own help names the split: `COPILOT_CACHE_HOME` is "Not affected by COPILOT_HOME", and "XDG_CONFIG_HOME and
  XDG_STATE_HOME do not move Copilot CLI's files" ([telemetry-off's copy](../2026-12-20-telemetry-off/results/copilot-help-environment.txt)).
  Its 399 MB is its unpacked runtime; github/copilot-cli issue 5685 reports that `--version` unpacks it before parsing
  any flag. telemetry-off did not see it, because it listed only files written after the session began.
- opencode's 125 MB in `~/.npm` is npm's own cache: its plugin install (the one telemetry-off traced) runs npm's
  installer library with npm's configuration (`packages/core/src/npm.ts` lines 91-104 and `npm-config.ts` at
  v1.19.6), so the cache sits where npm's `cache` setting says, `~/.npm` unless `npm_config_cache` or an `.npmrc`
  moves it; the XDG variables do not. It also left three Bun libraries (27 MB) in `/tmp`.
- In the offline dry run with XDG, Copilot's session unpacked its runtime a second time into `~/.cache/copilot`;
  the counted run with network did not, so that is not claimed.
- Claude Code's docs (claude-directory) say `CLAUDE_CONFIG_DIR` moves "your personal settings, session history,
  plugins, and `.claude.json` file", and that `child-logs/` from `claude remote-control` "stays in `~/.claude`"; this
  run did not use remote control. With the variable it also made the empty folders `/tmp/claude-1000` and
  `/tmp/cc-socks`, which the table does not count (see Limits).

## Already known
- anthropics/claude-code issue 1455 asks for XDG support; a maintainer answered in issue 67853 (17 Aug 2026) that
  Claude Code "doesn't read `XDG_CONFIG_HOME` directly" and that `CLAUDE_CONFIG_DIR` moves "settings, sessions, plugins".
- openai/codex issue 1980: "We decided to go with `~/.codex` instead, but we do honor `CODEX_HOME`" (a contributor, 8
  Aug 2025); a user reported `~/.agents` hard-coded in the skills loader (10 Feb 2026), which these runs did not see.
- github/copilot-cli issues 5685 (the unpacked runtime in the cache) and 1954 (XDG ignored).

## How it was measured
- Same image, tools, tarballs and session as [telemetry-off](../2026-12-20-telemetry-off/); the guest script
  ([harness/guest-xdg.sh](harness/guest-xdg.sh)) adds two modes. `var` sets the tool's variable to `~/y/<tool>`;
  `xdg` sets `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_CACHE_HOME` and `XDG_STATE_HOME` to `~/x/config`, `~/x/data`,
  `~/x/cache` and `~/x/state`. The targets exist, empty, before the session; the variables apply to the `--version`
  before the session and to the session. The guest lists everything under ~ before the session (`pre.txt`) and
  everything written after the session marker at the end (`snap/C/find.txt`); the committed guest script has ": it" added to its Existing-tool line (the test undoes it and checks the sum that ran); [harness/vyhodnot.py](harness/vyhodnot.py)
  groups both, [harness/where_chart.py](harness/where_chart.py) draws the grid from it.
- Network through the lab's exit proxy, as in telemetry-off. The runs were started by the operator with
  `systemd-run`; every file that ran on the host or in the VM was pinned by sha256 in the start script and checked
  against each run's provenance after boot ([harness/beh-net.sh](harness/beh-net.sh)).
- Three starts: claude and codex on TCG (20 and 21 Dec), gemini on KVM (21 Dec, `-b`), copilot and opencode on KVM (`-c`).
  Each run's `provenance.txt` names its accelerator; this question does not depend on it.
- Changes after the prediction was frozen: [predictions/changes.md](predictions/changes.md). The evaluator gained
  `pre.txt` (ZAMEK v2; the prediction's sum is the same in v1 and v2). The first start was stopped overnight and two
  Gemini runs of it were discarded; the time of the freeze in changes.md reads 23:31, the lock was written at 23:30:17.
- Kept out of the repository: serial logs, guest journals, the deny file and its sum in the provenance. In the committed
  `VSTUPY.sha256` and `boot-xdg.diff`, `~` stands for the host's home folder, so their sums differ from the pinned ones.

## Limits
- One run per cell; no login; the tool sat at its first screen. A working, signed-in session may write more, and
  elsewhere.
- Only files under ~ are grouped; `/tmp` is listed in the table but not judged. Only /home, /tmp, /var/tmp, /dev/shm
  and /run/user were searched.
- The evaluator counts files and links only: empty folders do not show (Claude Code's `/tmp/claude-1000` and
  `/tmp/cc-socks`, Copilot's `/tmp/copilot-<id>`). A file written and deleted before the last listing does not show
  either: the guest kept three listings, five minutes apart.
- `pre.txt` shows only that a file existed before the session marker; that the tool's `--version` wrote it is an
  inference (nothing else ran as the user before it).
- Default cells come from another measurement and miss what `--version` wrote before the session.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
