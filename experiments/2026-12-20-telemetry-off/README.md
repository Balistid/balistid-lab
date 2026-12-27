# telemetry-off: does turning telemetry off stop five coding CLIs' traffic?

## In short
I wanted to know whether the documented telemetry switch of five AI coding CLIs stops their network traffic. Each tool
ran in a fresh VM without a login, started and left untouched for 180 s at its first screen, once with the
defaults and once with the switch, then watched for an idle hour. I saw only host names and byte counts, through a
proxy ([table](results/telemetry-table.md)).

1. No tool left a process behind or connected at all during the idle hour, in 10 of 10 runs.
2. Codex 0.179.0: the switch removed `ab.chatgpt.com`. Both runs still downloaded 18 to 35 MB of OpenAI's plugin
   repository at start-up, which the telemetry switch does not cover.
3. Claude Code 2.1.353: 5 connections with the defaults, 2 with the switch; `raw.githubusercontent.com` and two of
   three `api.anthropic.com` connections went away.
4. Gemini CLI 0.74.1: the switch removed `play.googleapis.com` (8 846 B up); its update check on
   `registry.npmjs.org` stayed.
5. GitHub Copilot CLI 1.0.129: one connection to `api.github.com`, 1 885 B up, with and without its switch.
6. opencode 1.19.6, the npm latest (v2 comes via `opencode upgrade --major` and was not measured), has no
   telemetry, a maintainer wrote in its issue 5554. Both runs installed its plugin package from npm, 15 to 16
   connections and about 26 MB, as reported before; its switches stopped the model list from
   `models.opencode.ai` and its own update check.

One run per cell, one day, no login: this says what happened, not how often.
Full method, limits and raw data below. Newer tests, as short articles: [balistid.github.io](https://balistid.github.io/).

<img src="results/telemetry.svg" width="720" alt="For each of five coding CLIs, bytes sent up in the session by host
name, default against telemetry off; the idle hour was silent in every finished run.">

## Status
Status: **exploratory; 10 of 10 runs done.** Row 24 of [RESEARCH.md](../../RESEARCH.md). The
predictions were frozen by sha256 before the first counted run and reach main with the result.

## Question
When a coding CLI's documentation names a switch for telemetry, does a session with that switch reach fewer hosts and
send fewer bytes than the default, and does anything still connect or run afterwards? Each tool is its own cell: the
switch differs per tool and so does what it is documented to stop.

## Predictions
Frozen before the first counted run: [part a](predictions/telemetry-a.md) (Codex, Claude Code, Gemini) and
[part b](predictions/telemetry-b.md) (opencode, Copilot); `tests/test_telemetry_off.py` checks both against the locks.

| # | prediction (confidence) | mark |
|---|---|---|
| a1 | Codex, default: `ab.chatgpt.com` and `chatgpt.com` (85 %). Off: `ab.chatgpt.com` still reached (60 %). No Codex process after the session (85 %). | default: predicted (`chatgpt.com` was the plugin export, see Results). Off: **not as predicted**, `ab.chatgpt.com` was gone. Processes: predicted |
| a2 | Claude Code, default: a host besides `api.anthropic.com` / `claude.ai` (70 %). Off: at most `api.anthropic.com` remains (70 %). | default: predicted. Off: **not as predicted**, `platform.claude.com` remained |
| a3 | Gemini, default: a Google logging host such as `play.googleapis.com` (70 %). Off: a Google host still reached (55 %). | default: predicted. Off: **not as predicted**, only `registry.npmjs.org` remained |
| a4 | No process after the session and nothing sent in the idle watch (75 %). | predicted, 6 of 6 |
| a5 | Every off run sends fewer bytes up than its default run (70 %). | Codex 10 126 against 25 764 B, Claude Code 3 567 against 18 023 B, Gemini 1 978 against 10 824 B: predicted |
| b1 | opencode, default: `models.dev` (80 %). Off: no `models.dev` (70 %) and fewer connections (75 %). | **not as predicted**: the model list came from `models.opencode.ai`, never `models.dev`; off did not reach it. Fewer connections: predicted (15 against 17) |
| b2 | Copilot, default: a GitHub or Microsoft host (85 %). Off: such a host still reached (80 %), fewer bytes up (55 %). | hosts: predicted. Bytes up: **not as predicted**, 1 885 B in both |
| b3 | Neither leaves a process or sends anything in the idle watch (75 %). | predicted, 4 of 4 |

## Results
Session = the tool started in a terminal and left untouched for 180 s; idle = the hour after it. Numbers are `harness/vyhodnot.py`'s output on
the committed runs ([results/telemetry-table.md](results/telemetry-table.md)).

| tool | mode | session connections | B up | B down | idle connections | process left | hosts in the session |
|---|---|---|---|---|---|---|---|
| Codex 0.179.0 | default | 9 | 25 764 | 20 166 921 | 0 | none | ab.chatgpt.com, api.github.com (2), chatgpt.com, codeload.github.com, files.openai.com, raw.githubusercontent.com, registry.npmjs.org |
| Codex 0.179.0 | off | 5 | 10 126 | 37 530 164 | 0 | none | api.github.com (2), codeload.github.com, raw.githubusercontent.com, registry.npmjs.org |
| Claude Code 2.1.353 | default | 5 | 18 023 | 587 729 | 0 | none | api.anthropic.com (3), platform.claude.com, raw.githubusercontent.com |
| Claude Code 2.1.353 | off | 2 | 3 567 | 11 035 | 0 | none | api.anthropic.com, platform.claude.com |
| Gemini CLI 0.74.1 | default | 2 | 10 824 | 203 340 | 0 | none | play.googleapis.com, registry.npmjs.org |
| Gemini CLI 0.74.1 | off | 1 | 1 978 | 194 562 | 0 | none | registry.npmjs.org |
| Copilot CLI 1.0.129 | default | 1 | 1 885 | 510 883 | 0 | none | api.github.com |
| Copilot CLI 1.0.129 | off | 1 | 1 885 | 511 204 | 0 | none | api.github.com |
| opencode 1.19.6 | default | 17 | 59 875 | 27 414 657 | 0 | none | models.opencode.ai, registry.npmjs.org (16) |
| opencode 1.19.6 | off | 15 | 55 526 | 26 352 989 | 0 | none | registry.npmjs.org (15) |

A host name in the session is not proof of telemetry: the session includes start-up work, and I see only names and
sizes. Where the source is open, I traced the hosts that both runs of a tool reached:

- **Codex, plugin sync.** `codex-rs/core-plugins/src/startup_sync.rs` at rust-v0.179.0 syncs OpenAI's curated plugins
  at start-up: git, then GitHub over HTTP (`api.github.com/repos/openai/plugins` and its zipball from
  `codeload.github.com`, lines 23, 757 and 792), then, only when no local copy exists, an export archive from
  `chatgpt.com/backend-api/plugins/export/curated` (line 27). In the default run the GitHub download stopped at 3 569 B
  and the export came 10 s later from `files.openai.com` (17 968 656 B); in the off run GitHub delivered 35 356 072 B.
  The two runs differ by which path worked, not by the switch. Which of the two `api.github.com` connections belongs
  to the sync I infer from timing: the one open for the whole download.
- **Codex, update check and tip.** For an npm install it asks `api.github.com/repos/openai/codex/releases/latest` and
  `registry.npmjs.org/@openai%2fcodex` (`tui/src/updates.rs` lines 62 and 97-111), and fetches
  `raw.githubusercontent.com/openai/codex/main/announcement_tip.toml` (`tui/src/tooltips.rs` line 17).
- **opencode, dependency install.** `packages/opencode/src/config/config.ts` lines 448-472 at v1.19.6 install
  `@opencode-ai/plugin` from npm in each configuration folder in the background, with no flag around it;
  `~/.config/opencode` grew to 21 003 138 and 19 014 559 B. `OPENCODE_DISABLE_MODELS_FETCH` stopped
  `models.opencode.ai` (753 510 B down) and left `~/.cache/opencode` empty (7 164 117 B with the defaults).
  `OPENCODE_DISABLE_AUTOUPDATE` also stops its update check, a GET of `<registry>/opencode-ai/latest`
  (`cli/upgrade.ts` line 23, `installation/index.ts` lines 222-224): the default session showed "/update to upgrade
  to OpenCode 2.0", the off session did not. Which of the default run's npm connections were that check, the
  proxy log cannot tell.
- **Gemini.** `packages/core/src/telemetry/clearcut-logger/clearcut-logger.ts` at v0.74.1 sends to
  `play.googleapis.com/log` (line 244) and creates no logger when usage statistics are off (lines 340-342);
  `packages/cli/src/ui/utils/updateCheck.ts` asks npm for the latest version under
  `general.enableAutoUpdateNotification` (line 60), a different setting. Without a login, the off run reached no
  Google host, so the calls reported in google-gemini/gemini-cli issue 29182 did not show here.
- **Claude Code and Copilot** are closed source; I did not inspect their binaries and do not name what their hosts
  carry.

## Already known
Others reported this before; this measures the same question under one harness, it is not a discovery.
- Claude Code: anthropics/claude-code issue 113158.
- Gemini CLI: google-gemini/gemini-cli issue 29182 (calls that the switch does not stop).
- Codex: openai/codex issue 64587.
- opencode: anomalyco/opencode issue 5554 (maintainer: the tool has no telemetry; the issue is about calls to a model list).
- opencode's plugin install with every `OPENCODE_DISABLE_*` flag set: anomalyco/opencode issue 52144 (1.18.32, closed
  when v2 came out), a proposed switch in 37888 (closed), and for v2 the open 57742 and 57743.
- Earlier host comparisons while the tools worked: Chaser Systems (Nov 2025) and ccleaks.com (Oct 2026).
- Configuration-only audit: ookangzheng.com (Nov 2026).

## How it was measured
- Each tool at its npm `latest` (checked again on 20 Dec 2026, 16:47 UTC: unchanged for all five).
- One fresh VM per cell (Arch cloud image, QEMU TCG, the Lab's `boot.py`), no login, no account. The tool comes from
  npm with a checked sha512 (`harness/a/VSTUPY.sha256`, `harness/b/VSTUPY.sha256`). The guest's only way out is one
  forwarding rule to codex-daemon's [proxy.py](../2026-12-19-codex-daemon/harness/proxy.py), booted by its
  `boot-cdw.py`; the proxy reads the TLS server name and forwards the bytes unread. No TLS decryption.
- In the guest ([harness/a/guest-tele.sh](harness/a/guest-tele.sh), part b adds two tools): the tool starts in a
  terminal and gets no input for 180 s, then a 3600 s idle watch; processes sampled every 10 s, home folders sized 60 s after the session and at the
  end, a guest resolver logs the names asked. A run counts only if the tool's own process is in at least 3 samples of
  the session; offline dry runs checked each pattern on a live process first.
- The switches ("off" runs), with their documentation:

| tool | switch | documentation |
|---|---|---|
| Codex CLI 0.179.0 | `[analytics]` `enabled = false` in `~/.codex/config.toml` | learn.chatgpt.com/docs/config-file/config-reference (read 19 Dec 2026): "Setting this to `false` disables the built-in Statsig metrics exporter" |
| Claude Code 2.1.353 | `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` | code.claude.com/docs/en/data-usage and /env-vars (read 19 Dec 2026); it turns off more than telemetry (updates, release notes, feature flags) |
| Gemini CLI 0.74.1 | `{"privacy": {"usageStatisticsEnabled": false}}` in `~/.gemini/settings.json` | `docs/reference/configuration.md` lines 505-510 and 3164-3173 at tag v0.74.1 |
| opencode 1.19.6 | `OPENCODE_DISABLE_AUTOUPDATE=1`, `OPENCODE_DISABLE_MODELS_FETCH=1` | `packages/web/src/content/docs/cli.mdx` lines 695 and 706 at v1.19.6; no telemetry switch is documented |
| Copilot CLI 1.0.129 | `COPILOT_TELEMETRY_DISABLED=true` | its own `copilot help environment` ([results/copilot-help-environment.txt](results/copilot-help-environment.txt)): "Copilot-owned GitHub and Entra authentication telemetry"; not OpenTelemetry or server-side telemetry. `COPILOT_OFFLINE` turns off all network access and needs a local model, so it was not tested |

- Recompute: `python3 -I harness/vyhodnot.py results/<run>` prints one run's table; `results/telemetry-table.md` is
  its output on all committed runs (the test checks that). `python3 -I harness/telemetrie_graf.py --runs results --out
  results/telemetry.svg --check-evaluator harness/vyhodnot.py` draws the chart and checks its totals against it.
- Changes after the predictions were frozen, none to a predicted outcome: [part a](predictions/changes-a.md),
  [part b](predictions/changes-b.md). The evaluator first counted a connection at its close; review caught it before
  any counted result was read. In the committed `beh-net.sh` of both parts, one comment names "the operator" where the
  locked copy named a person, so those two files do not match their lock lines; every other locked file does.
- Kept out of the repository: serial logs, guest journals, the full file inventories and the proxy's deny file (it
  holds the host's addresses). Each run keeps its proxy log, DNS log, process samples, sizes and, for Codex, the final
  file list.

## Limits
- One run per cell, one day; every number is one run. No login: a signed-in tool, and server-side or account
  telemetry, may differ.
- Network metadata only: names, bytes, times. What was sent is unknown. TCP 443 over IPv4 only; QUIC cannot leave.
- No input: each tool sat at its first screen (Codex "Sign in with ChatGPT", Claude Code's theme choice, Gemini and
  Copilot "Do you trust the files in this folder?"). So `ab.chatgpt.com` and `play.googleapis.com` were reached
  before any sign-in or trust answer. A working session may contact more.
- 180 s and one idle hour: a daily or longer timer is not seen. The session ends with the tool stopped by a timeout,
  so anything sent at exit may be cut: Gemini's default run asked DNS for `play.googleapis.com` 0.3 s after the stop
  and opened no connection. The silent idle hour is about connections.
- The proxy holds 16 connections at a time. In opencode's default run it turned 2 away ("no free slot", 53 and 54 s
  into the session); the table counts them on their own line, without a host name.
- QEMU without KVM; irrelevant to host names and bytes.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
