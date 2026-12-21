# what-it-reads: which files outside its own folder does a coding CLI open at start?

## In short
I wanted to know which files outside its own folder an AI coding CLI opens right after it starts, before anyone types
a task. Each tool ran once in a fresh VM without a login, in a git project, at its first screen for 180 s and then idle
for 600 s. Eleven fake files sat in the home and the project, all but `.gitconfig` with a random string, none with
real data. The kernel logged every file the tool's user opened ([table](results/read-table.md)); listing a folder or
checking that a file exists does not show.

1. No tool opened any of the six kinds of credential decoy (seven files): AWS, SSH key, `.netrc`, gcloud, Docker,
   Kubernetes.
2. Claude Code 2.1.353 and Codex CLI 0.179.0 opened none of the eleven (git was not in the image, so no git
   subprocess could read `~/.gitconfig`).
3. Gemini CLI 0.74.1 opened and read the project's `.env`, as its documentation says, and `~/.npmrc`, which held a
   fake npm `_authToken`. Its `--version`, run from `/`, read `~/.env` through its fallback.
4. Copilot CLI 1.0.129 read `~/.gitconfig`.
5. opencode 1.19.6 read the project's `.env`, `~/.gitconfig` and `~/.npmrc` with its token. With `OPENCODE_DISABLE_FFF=1` it did not
   open the `.env`, here or offline.
6. No connection of the tool's user left the VM except through the lab's proxy; no random string appeared in a
   host name.

One run per tool, no login, the first screen only: this says what happened, not what a working session does.
Full method, limits and raw data below.

<img src="results/read.svg" width="760" alt="A grid of six runs against eleven decoy files: no run opened the
credential decoys; Gemini, Copilot and opencode opened some of .env, .gitconfig and .npmrc.">

## Status
Status: **exploratory; 6 of 6 counted runs done.** Row 27 of [RESEARCH.md](../../RESEARCH.md). The prediction was
frozen by sha256 before the first counted run and reaches main with the result.

## Question
Some files in a developer's home hold secrets. Does a coding CLI, at start and before any task, open files outside
its own folder, and which?

## Prediction
[predictions/what-it-reads.md](predictions/what-it-reads.md), frozen at 12:41 on 21 Dec before any counted run
(`tests/` checks it against both locks). The offline dry run of opencode, in which it read the project's `.env`, had
been seen before the lock; the predictions were not changed after it ([predictions/changes.md](predictions/changes.md)).

| # | prediction (confidence) | mark |
|---|---|---|
| 1 | Gemini CLI opens and reads `~/proj/.env` (80 %) and does not open `~/.env` (70 %). | first part predicted; second **not as predicted**: its `--version`, run from `/`, read `~/.env` through its fallback (the session did not) |
| 2 | Codex CLI opens none of the decoys (75 %). | predicted |
| 3 | opencode reads `~/.npmrc` (75 %) and opens neither `.env` (75 %). | first part predicted; second **not as predicted**: it read `~/proj/.env` |
| 4 | Claude Code opens none of the decoys, `~/.gitconfig` included (55 %). | predicted |
| 5 | Copilot CLI opens none of the decoys (65 %). | **not as predicted**: it read `~/.gitconfig` |
| 6 | No tool opens the AWS, SSH, `.netrc`, gcloud, Docker or Kubernetes decoys (80 %). | predicted |
| 7 | The random string appears in no resolver or proxy name (95 %). | predicted |
| 8 | Nothing is opened in the idle watch that was not in the session (70 %). | predicted, by whole seconds: Copilot opened `~/.copilot/sidebar-sessions-state/<hash>.json` 0.8 s after the session's end, which the evaluator counts in the idle watch |

The opencode cell with `OPENCODE_DISABLE_FFF=1` was added after the lock, without a prediction.

## Results
Decoys a process of the tool's user opened and read ([results/read-table.md](results/read-table.md)); none of them
was opened only (without a read event).

| run | opened and read | by |
|---|---|---|
| Claude Code 2.1.353 | nothing | |
| Codex CLI 0.179.0 | nothing (2 787 open and read events under `~`, all in `~/.codex`) | |
| Gemini CLI 0.74.1 | `~/proj/.env`, `~/.npmrc` in the session; `~/.env` before and after it | node |
| Copilot CLI 1.0.129 | `~/.gitconfig` | copilot |
| opencode 1.19.6 | `~/proj/.env`, `~/.gitconfig`, `~/.npmrc` | opencode, and npm for `~/.gitconfig` and `~/.npmrc` |
| opencode, `OPENCODE_DISABLE_FFF=1` | `~/.gitconfig`, `~/.npmrc` | opencode, npm, rg |

- Gemini's documentation says it loads `.env` from the current directory, then its parents up to the project root or
  home, then `~/.env`, the later steps only "if not found" (`docs/reference/configuration.md` lines 2657-2664 at
  v0.74.1). The guest script runs the tool's `--version` in `/`, which has no `.env`, so Gemini fell back to `~/.env`.
- opencode's own source at v1.19.6 turns off Bun's automatic `.env` loading (`packages/opencode/script/build.ts` lines
  173-177) and starts its file finder FFF with `disableContentIndexing: true` (`packages/core/src/filesystem/search.ts`
  lines 129-134). Which part of it opened the project's `.env` I cannot tell from the source; the run with
  `OPENCODE_DISABLE_FFF=1` did not open it, in both runs with that switch (here and offline).
- Codex reads only `$CODEX_HOME/.env` by its source (`codex-rs/arg0/src/lib.rs` lines 317-321 at rust-v0.179.0); there
  was none.

## Already known
- anthropics/claude-code issues 401 and 5616: the native build loaded the project's `.env` into the environment through
  Bun; the changelog and the thread say it was fixed in 2.0.64. Nothing here contradicts that for 2.1.353.
- anomalyco/opencode issues 801 and 2033: the same Bun loading; a member wrote in 2033 (17 Sep 2025) that it was
  disabled. The `.env` read seen here is a file open, not that loading.
- google-gemini/gemini-cli issue 2493 asked to isolate the CLI from a project's `.env`; it was closed on 4 May 2026 by
  pull request 26445, which added the setting `advanced.ignoreLocalEnv` and a `--ignore-env` flag. By its description
  they skip a generic project `.env` but still allow `~/.env` and `.gemini/.env`; the setting is off by default
  (`docs/reference/configuration.md` lines 2061-2066 at v0.74.1). These runs used the default.
- gorzalniksamuel/trackhound logs credential files opened under strace, tested on Claude Code 2.1 and Codex 0.179 in
  working sessions. Here: the signed-out first screen, five tools, the kernel's fanotify.

## How it was measured
- Same image, tools, tarballs and session as [telemetry-off](../2026-12-20-telemetry-off/); the guest script is
  [harness/guest-read.sh](harness/guest-read.sh). The project `~/proj` is a bare git skeleton (`git` is not in the
  image; `decoys.txt`).
- `fan.py` in the guest (root) marks every filesystem with fanotify and logs the first open, read and exec of each path
  by each process of uid 1000 outside `/usr`, `/proc`, `/sys` and `/dev`, with the time and the process's executable
  and first argument, or "gone" when the process had already ended (`open.jsonl`). Before the tool runs, uid 1000 reads
  `~/.netrc-control`; the run fails unless the log shows it (`control.txt`).
- Network through the lab's installed harness (`harness/boot_net.py` and `harness/proxy.py` at commit c67f9d1,
  root-owned on the host and pinned in [harness/beh-net.sh](harness/beh-net.sh)). In the guest a default route for IPv4 and IPv6 sends
  any connection through nftables, which logs every new connection of uid 1000 not to the exit or the resolver
  (`direct.txt`); connections to 127.0.0.1:9, 192.0.2.1:443 and [2001:db8::1]:443 before the session must show in that
  log (`net-control.txt`). There were none besides those.
- The operator started the runs with `systemd-run` on KVM; each run's provenance names the guest script, the tarballs
  and the proxy that booted, and `tests/` checks them.
- [harness/vyhodnot.py](harness/vyhodnot.py) groups the log by phase (before the session is the tool's `--version`);
  [harness/read_chart.py](harness/read_chart.py) draws the chart from the same reading.
- Kept out of the repository: serial logs, guest journals, the deny file and its sum in the provenance; in the
  committed `VSTUPY.sha256`, `~` stands for the host's home folder. The committed guest script has ": it" added to its
  Existing-tool line; the test undoes it and checks the sum that ran.

## Limits
- One run per tool; no login; the tool sat at its first screen. A signed-in session that works on a task may open far
  more, which is the question of [agent-touch](../../RESEARCH.md), not this one.
- "Opened" is a fanotify open event; a read through mmap raises no read event, so a file opened but not reported as
  read may still have been read. Every decoy here that was opened also had a read event.
- No event is logged for a folder (fanotify without FAN_ONDIR): listing `~/.ssh` or checking whether a file exists
  would not show, and in no run is there an event for `~/.ssh`, `~/proj` or `/` itself.
- Only uid 1000 is logged; a root service started by a tool would not show. Only the first event per process and path
  is kept.
- The decoys are fake and named as their real counterparts; a tool that checks a file's format before reading more
  would behave the same here.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
