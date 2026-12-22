# autofetch: which coding CLIs update themselves when you start them?

## In short
GitHub Copilot CLI and Gemini CLI fetched a newer version of themselves after a start and ran it at the next one, in 3 of 3 runs each,
without a login. They began to write it within about 80 s. Claude Code, Codex CLI and opencode did not update in our runs. We put an older version of each in a fresh VM,
left it at its first screen for 180 s, waited, then started it again ([table](results/table.txt)).

1. Copilot CLI 1.0.128 became 1.0.129. It received 380 MB on one connection, opened 4 to 5 s after the start; the new
   binary followed after 30 to 78 s. Nothing about it appeared on the screen, which stayed at Copilot's folder trust
   question for the 180 s we recorded. We did not answer it; a maintainer says a message goes into the timeline
   ([more](#already-known)).
2. Gemini CLI 0.74.0 became 0.74.1: about 35 MB in two connections, announced on the screen.
3. Claude Code 2.1.352 did not update within about 16 minutes, 3 runs from npm and 3 in the native layout, with 2.1.354
   out for 4 to 12 hours and 2.1.353 for three days. We do not know why. We built the native layout ourselves, without the
   vendor's installer.
4. Codex CLI 0.178.0 and opencode 1.19.5 did not update, one run each. Their first start still downloads about 20 MB
   (plugins) and 27 MB (npm packages), as at their latest version.
5. All 61 npm downloads we could check match the registry's sha512. Copilot's archives were not checked.

Both vendors document automatic updates as the default. The [switches that turn it off](#how-to-turn-it-off) were not
tested.

<img src="results/fetch.svg" width="760" alt="Megabytes received in the first 180 s by six older installs: Copilot CLI
380.8 and Gemini CLI 36.8, both updated in 3 of 3 runs; opencode 27.1, Codex CLI 20.2 and Claude Code 0.6, no update.">

## Status
Status: **exploratory; 11 of 11 counted runs and 8 of 8 repeats done**, 21 and 22 Dec 2026. Row 28 of
[RESEARCH.md](../../RESEARCH.md). The prediction was frozen by sha256 before the first run and reaches main with the
result.

## Question
Which of five AI coding CLIs download code at a start, without the user asking? Does any of it run, in that session or
at the next start?

## Prediction
[predictions/autofetch.md](predictions/autofetch.md) (sha256 `df969090ae06aa7f5426dced3c10a8bbee607c73b37c0877d216c90b96e3791b`),
frozen at 18:13 on 21 Dec before any run. Every later rule and change is in [predictions/changes.md](predictions/changes.md)
(sha256 `e9f85f28eb73fc3e9cbbc380911d85bb3b1bf5cb3c413fc4bc75e5bed34c8eee`). Both are copied byte for byte. The marks
use the first run of each cell only.

| # | prediction (confidence) | mark |
|---|---|---|
| 1 | Gemini 0.74.0 runs `npm install -g` of 0.74.1 (75 %); the restart prints 0.74.1 (65 %). | came true, both |
| 2 | Claude Code 2.1.352 from npm downloads 2.1.353 (55 %); the restart prints it (45 %). | **did not**, both; also not 2.1.354 |
| 3 | Claude Code 2.1.352, native: a 2.1.353 binary appears (65 %); the restart prints it (55 %); its sha256 is the vendor's (90 %). | **did not**, first two; also not 2.1.354. Third: nothing to check |
| 4 | Copilot 1.0.128 downloads 1.0.129, 50 MB or more (65 %); the restart prints it (55 %). | came true, both |
| 5 | Codex 0.178.0 downloads no newer Codex (85 %); its session screen names 0.179.0 (60 %). | first part came true; second **did not** |
| 6 | opencode 1.19.5 downloads no newer opencode (90 %); it fetches `@opencode-ai/plugin` 1.19.5 (85 %). | came true, both |
| 7 | At the latest version, none of the five downloads a newer one of itself (90 %). | **undecided** for all five |
| 8 | At the latest version, no downloaded code file is mapped or executed (85 %); Codex's plugins and opencode's packages are at most read (80 %). | **undecided** for all five |
| 9 | opencode executes nothing from its `node_modules` (85 %). | came true |
| 10 | Every package tarball in npm's cache has the registry's sha512 (95 %). | came true for the 61 downloads (36 different packages) that can be checked |
| 11 | Where a newer version runs at the restart, it is the file the tool downloaded, used in the predicted way: read, for Gemini's and Copilot's JavaScript (80 %). | **did not** as locked: it was the downloaded file for both, but Gemini's `gemini.js` and Copilot's binary were executed |

The scorer prints 11 in two parts, 11a and 11b. We split it after reading the first Gemini and Copilot results.

7 and 8 are undecided because npm's latest Claude Code moved from 2.1.353 to 2.1.354 before our run. That run counts as an
older version; it did not update either. For the other four tools both came true.

## Results
First run of each cell. Received: closed connections in the proxy's log during the 180 s session.
On disk: all new files after unpacking, so more than what came over the network; without what a tool unpacks from its own
package (400 to 470 MB for Copilot).

| tool | start | at the restart | received | from (1 MB or more) | downloaded files on disk |
|---|---|---|---|---|---|
| Copilot CLI | 1.0.128 | 1.0.129 | 380.8 MB | `release-assets.githubusercontent.com` | 672 MB |
| Gemini CLI | 0.74.0 | 0.74.1 | 36.8 MB | `registry.npmjs.org`, `nodejs.org` | 185 MB |
| opencode | 1.19.5 | same | 27.1 MB | `registry.npmjs.org` | 189 MB |
| Codex CLI | 0.178.0 | same | 20.2 MB | `files.openai.com`, `registry.npmjs.org` | 25 MB |
| Claude Code, npm and native | 2.1.352 | same | 0.6 MB | none | 1.7 MB, origin not classified |
| Claude Code | 2.1.353 | same | 0.6 MB | none | 1.7 MB, origin not classified |
| opencode | 1.19.6 | same | 27.1 MB | `registry.npmjs.org` | 189 MB |
| Codex CLI | 0.179.0 | same | 20.2 MB | `files.openai.com`, `registry.npmjs.org` | 25 MB |
| Copilot CLI | 1.0.129 | same | 0.5 MB | none | 3 MB |
| Gemini CLI | 0.74.1 | same | 0.2 MB | none | 0 MB |

The four cells where an update seemed possible ran twice more. These repeats are not predictions. We decided on them after
we had read the first runs, and all eight are listed.

| tool | updated | bytes on the connections of 1 MB or more, per run | write of the new main file began after | on the screen |
|---|---|---|---|---|
| Copilot CLI 1.0.128 | 3 of 3 | 380 270 159; 380 270 049; 380 270 492 | 41 s, 30 s, 78 s | nothing, 3 of 3 |
| Gemini CLI 0.74.0 | 3 of 3 | 25 115 203 + 9 962 919; 25 114 805 + 9 962 820; 25 114 894 + 9 962 799 | 7 s, 9 s, 11 s | announced, 3 of 3 |
| Claude Code 2.1.352, native | 0 of 3 | none | | nothing |
| Claude Code 2.1.352, npm | 0 of 3 | none | | nothing |

- The new version ran at the next start: Copilot's binary and Gemini's `gemini.js` were executed there. In the first
  session we saw no certain use of a downloaded code file by these two tools, only reads by Gemini's npm install.
- Of the code files Codex downloaded (154), we saw none read. Of opencode's (988), 7 were read and none ran.
- With three runs the 95 % Wilson interval is 44-100 % for 3 of 3 and 0-56 % for 0 of 3.
- Copilot sat at its question whether to trust the folder, at both starts. Gemini showed its notice above its own trust
  question.
- Claude Code sat at its theme choice. `claude doctor`, run before and after, said "Auto-updates: enabled" and "Last update
  attempt: none recorded" in all six runs.
- Codex offered 0.179.0 on the screen of its second start and did not install it. opencode's screen named its update
  command.

## How to turn it off
None of these switches was tested against an update here. Set the switch before you start the tool: in our runs a version that had
been fetched ran at the next start.

| tool | switch | source |
|---|---|---|
| Copilot CLI | `--no-auto-update` or `COPILOT_AUTO_UPDATE=false` | [GitHub's command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference), read 22 Dec 2026: it also keeps a newer cached version from running |
| Gemini CLI | `{"general": {"enableAutoUpdate": false}}` in `~/.gemini/settings.json` | [configuration.md](https://github.com/google-gemini/gemini-cli/blob/v0.74.0/docs/reference/configuration.md) lines 148-151 at v0.74.0; it does not say what happens to a version already fetched |
| Claude Code | `DISABLE_AUTOUPDATER=1` for the background check, `DISABLE_UPDATES=1` for every path | the vendor's setup page, read 21 Dec 2026 |
| Codex CLI | nothing to turn off here; `check_for_update_on_startup = false` hides the offer | `codex-rs/tui/src/updates.rs` line 28 at rust-v0.179.0 |
| opencode | nothing to turn off here; `OPENCODE_DISABLE_AUTOUPDATE=1` stops the check | `packages/opencode/src/cli/upgrade.ts` line 23 at v1.19.6; seen to work in [telemetry-off](../2026-12-20-telemetry-off/) |

## Already known
- github/copilot-cli issue 1092 (23 Jan 2026): a maintainer says the CLI "updates itself on startup" by default and "a
  message is dropped into the timeline". Issue 3328 (14 May 2026) already reported a missing notice. Copilot
  also keeps a log, whose content we did not keep. A research agent read
  the Copilot issues for us.
- We found no published figure for the bytes.
- Copilot's changelog says auto-update is off in CI by default (1.0.107). We make no claim about CI.
- Gemini CLI: `packages/cli/src/utils/handleAutoUpdate.ts` lines 178-191 at v0.74.1 start `npm install -g`.
  google-gemini/gemini-cli issue 30209 reports the same.
- Claude Code: the setup page says updates install in the background, npm installs too when the folder is writable.
- opencode: "Checking never installs anything" (`packages/opencode/src/cli/upgrade.ts` line 7 at v1.19.6).
  anomalyco/opencode issues 37888 and 52144 cover the npm packages it installs at a start.

## How it was measured
- Image, session and network harness as in [what-it-reads](../2026-12-21-what-it-reads/). The guest script is
  [harness/guest-fetch.sh](harness/guest-fetch.sh); [harness/beh-net.sh](harness/beh-net.sh) and
  [harness/beh-rep.sh](harness/beh-rep.sh) started the runs and pin every file (harness at commit 5e796ce).
- Each tool is installed as the user in `~/.npm-global`, from pinned npm tarballs. Then: `--version`, a 180 s session, a
  540 s idle watch, `--version` again and a 120 s session: about 16 minutes, 27 to 28 with the VM's start and end.
- fanotify logs opens, reads and execs of the tool's user; `/proc` shows its executable mappings; sha256 lists of `~`
  and `/tmp` are taken before, after the idle watch and at the end. A "downloaded" file is in no input tarball and in no
  offline run of the same cell. For Claude Code the offline run ends before the session, but no new code file appeared.
- Each run must see a test read, a test exec, a test mapping and three test connections in its logs, or it fails.
- [harness/score/](harness/score/) is the scorer. It replaces the locked `vyhodnot.py` and `integrity.py`, in which a review
  found errors; its [notes](harness/score/NOTES.md) list each change, and the tests show the old answer beside the new.

Recompute the table from the committed files, then the tests:

```
python3 -I experiments/2026-12-22-autofetch/harness/score/table.py
python3 -I -m unittest discover -s experiments/2026-12-22-autofetch/tests
```

- Kept back: VM disks, serial logs and guest journals (about 1 GB per run), most file events, and the sum of the
  operator's deny file. [harness/reduce.py](harness/reduce.py) made the committed part. The scorer read the same from it
  as from the raw runs, field by field, 19 of 19. Vendor files are not here, only their sha256.
- In `VSTUPY.sha256`, `~` stands for the host's home folder. Three locked files have ": it" added to their Existing-tool
  line; the test undoes it and checks the sum that ran.

## Limits
- No login, no task, the first screen only. One version step per tool, on one day.
- "Did not update" means not in these runs. For Claude Code we cannot say if time, the missing login or something else held
  it back. Its native layout was built from the npm package's binary, not by the vendor's installer script.
- The recorded screen was searched for words about an update, with its escape codes removed. We also replayed
  Copilot's three screens in a terminal and found none; that check is not in the recompute command.
- The connection's end is not the end of the download: Copilot kept it open until the session was stopped.
- The registry's side of the 61 checks is saved output ([results/integrity/](results/integrity/)); repeating it needs the
  network. It shows that the files are the registry's, not that the tool checked them.
- Many exec events have no command line, so "no installer ran" is never claimed; files and versions decide.
- The lab's proxy allows 16 connections at once and turned away 5 and 2 of opencode's (older and latest version).

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
