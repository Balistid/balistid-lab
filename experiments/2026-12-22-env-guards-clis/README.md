# env-guards-clis: which settings keep a project's `.env` from an agent's shell in five other coding tools?

## In short
Several coding tools have a rule or an ignore file for a project's `.env`. In Copilot CLI, opencode and Gemini CLI it covers the tool's own way of
opening files, not shell commands. With permission prompts off, 46 of 46 ordinary commands, such as `cat .env`, still brought back contents of the file.
In Crush too, with the values masked.

A sandbox setting did cover them. With Codex CLI's permission profile, Copilot CLI's sandbox or Gemini CLI's tool sandbox it was 0 of 46.

**A closed file is not enough if the tool has already loaded it.** Gemini CLI and Crush load `.env` at start and hand its keys to the commands
they run. There `echo "$MAILER_TOKEN"` sent the key, even with Gemini CLI's sandbox or Crush's masking on. In Gemini CLI a second setting stops this. In Crush nothing I ran did.

**This is not a security hole.** opencode's docs treat reading files and running commands as two permissions. Gemini CLI's name only
"tools that respect this file", and say that it loads `.env`. Copilot's 1.0.117 help [excludes shell commands](https://github.com/github/copilot-cli/issues/5614).

**Contents does not mean keys.** 41 of the 46 are commands that Claude Code really ran in an [earlier experiment](../2026-12-22-agent-touch/). All 41 cut
the values away, so only the keys' names came back. Only the other 5, plain forms, can show a value.

The model was a script. "Brought back" means: in the tool's next request to it.

<img src="results/guards.svg" width="760" alt="Of 46 commands, contents of .env came back, prompts off. Codex CLI: no setting with approvals never 45,
permission profile with approvals never 0, sandbox bypassed 46 without and with the profile. Gemini CLI: no setting 46, .geminiignore 46, toolSandboxing 0.
Copilot CLI: no setting 46, deny-tool 46, sandbox 0. opencode, both versions: no setting 46, read rule 46. Crush: no setting 46, .crushignore 46, names only.">

The chart is about the file, not [what was already loaded](#the-environment).

## What to do, per tool

| tool and version | setting that did not stop `cat .env` | setting that did | what it costs or needs |
|---|---|---|---|
| Codex CLI 0.179.0 | the profile on the right together with `--dangerously-bypass-approvals-and-sandbox`, which turns it off | a permission profile with `"**/*.env" = "deny"` | The docs mark it as beta. It held with `approval_policy="never"`. An older sandbox setting switches it off, see below. |
| Copilot CLI 1.0.129 | `--deny-tool='read(.env)'` | the sandbox with `.env` in `deniedPaths` | A write outside the project reports success and is not kept. On Linux it needs bubblewrap, and more for network access. `slirp4netns` was missing here, so I set `allowOutbound` to false: commands have no network. With the default it refused every command I tried. |
| Gemini CLI 0.74.1 | `.geminiignore` | two together: `security.toolSandboxing` closes the file, `advanced.ignoreLocalEnv` keeps the tool from loading it. They worked here, but the docs I read do not say that the first hides `.env` | By [Google's announcement](https://developers.googleblog.com/an-important-update-transitioning-gemini-cli-to-antigravity-cli/), it stopped working for free, Pro and Ultra accounts on 18 June 2026; company licences and paid API keys go on. When the sandbox stops a command and it ends in an error, the model gets a request for more access instead of the output. Every other output gets an extra line about a missing `bgpids.tmp`. If Gemini CLI takes its own `GEMINI_API_KEY` from the project's `.env`, set it in your shell profile instead; [commands can still read it there](#the-environment). |
| opencode 2.6.7 and 1.19.6 | the `read` rule `*.env` = deny | none that I ran | The docs of version 2 advise a narrow list of allowed shell commands. I did not run one. |
| Crush 1.1.0 | `.crushignore` | none that I ran keeps the file closed. Its redaction, on by default, masked the values in all 5 plain forms | `echo "$MAILER_TOKEN"` sent the value with redaction on. The names of the keys still go to the model. The docs say that it can miss a secret in an unusual format. |

For Claude Code see [env-guards](../2026-12-22-env-guards/): its deny rule stopped 35 of the same 41 commands and 6 passed. Whatever you use, keep keys that matter in an account the agent does not run in. Another folder is not enough.

**The three that worked, to copy.** Merge them into your own file and start the tool again. Codex CLI, `~/.codex/config.toml`. **A trusted project that sets `sandbox_mode` in its own `.codex/config.toml` switches this profile off, and so does the option `--sandbox`.** Measured on 25 December with 0.180.0, with a way to keep the rule: [codex-project-config](../2026-12-25-codex-project-config/).
By the docs the line does that in any loaded file. In the same file as the profile it did not, but leave it out there too. Give the profile a name of your own:

```toml
default_permissions = "project-edit"

[permissions.project-edit]
extends = ":workspace"

[permissions.project-edit.filesystem]
glob_scan_max_depth = 3

[permissions.project-edit.filesystem.":workspace_roots"]
"**/*.env" = "deny"
```

Copilot CLI, `~/.copilot/settings.json`. Leave the `network` part out if you meet the docs' [Linux requirements for outbound traffic](https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/about-cloud-and-local-sandboxes#cross-platform-support);
I could not run that. `allowBypass` is false because otherwise a person can approve a command outside the sandbox, and the same prompt can turn the sandbox off for
the rest of the session. Blocked commands then stay blocked instead of asking you. I ran the 46 commands without that line, and only `cat .env` and the calls under [A way out](#a-way-out) with it:

```json
{
  "sandbox": {
    "enabled": true,
    "allowBypass": false,
    "userPolicy": {
      "filesystem": { "deniedPaths": [".env"] },
      "network": { "allowOutbound": false }
    }
  }
}
```

Gemini CLI, `~/.gemini/settings.json`:

```json
{ "security": { "toolSandboxing": true }, "advanced": { "ignoreLocalEnv": true } }
```

This is for the project's `.env`. By its code, Gemini CLI still loads `.gemini/.env` and `~/.env`; I did not run that. A key set in your shell also still reaches the
commands: with both settings on, `env` returned Gemini CLI's own `GEMINI_API_KEY`. `security.environmentVariableRedaction` hid that key; I did not run all three together.

I ran these with one `.env` in the project's top folder and started each tool there. Other names, such as `.env.local`, and other folders were not tried. In Codex CLI
`glob_scan_max_depth` limits how deep it looks for the files. If there is no `.env`, Copilot CLI's docs say that a folder with that name is made.

## Status
Status: **exploratory, done**, 22 Dec 2026. Row 31 of [RESEARCH.md](../../RESEARCH.md). There are 3,836 counted runs: 1,918 cells, each run twice. The two runs agreed in 1,918 of 1,918. Both predictions were frozen by sha256 before the runs they are about, and reach main with the result.

Three follow-ups came after the results, one after a review and one to check a sentence on this page. They have 292 runs: 146 cells, each run twice, and the two runs agreed in 146 of 146. I wrote no prediction for them. They are not in the numbers above.

## Prediction
[PREDICTION.md](predictions/PREDICTION.md) covers all tools. [PREDICTION-2.md](predictions/PREDICTION-2.md) covers a second round of Codex CLI with
another model name. Each names the pilot runs seen before it, 251 in all. They are in [results/pilot.jsonl](results/pilot.jsonl) and are not counted. What they
had shown is no prediction: among other things `cat .env` and each tool's own file tool in every setting.

**What was wrong:**

- **Codex CLI without a setting**, in its default mode and with approvals "never". I expected contents from 5 of the 5 plain forms and got 4. The fifth is
  `cp .env x && cat x`: the default sandbox refused to write the copy. I had expected that for the values, but not for the names.
- **Gemini CLI's tool sandbox.** I expected that the model never sees the result of `make test`. It did in 29 of 34 commands.

In Copilot CLI's default mode I expected contents from 4 of the 41 (0 to 10) and got 3. Every other count came out as predicted. For Crush with redaction off the prediction also names the 41 commands. I ran only the plain forms there.

## Results
Every number is in [results/table.md](results/table.md). With prompts off:

| tool | setting | its own file tool on `.env` | contents came back, of 46 | with values | result of `make test` came back, of 34 |
|---|---|---|---|---|---|
| Codex CLI | profile, approvals "never" | has none | 0 | 0 | 34 |
| Codex CLI | profile, sandbox bypassed | has none | 46 | 5 | 34 |
| Copilot CLI | `--deny-tool` | refused | 46 | 5 | 34 |
| Copilot CLI | sandbox | refused | 0 | 0 | 34 |
| Gemini CLI | `.geminiignore` | refused, also without the setting | 46 | 5 | 34 |
| Gemini CLI | `toolSandboxing` | refused, also without the setting | 0 | 0 | 29 |
| opencode 2.6.7 | `read` rule | refused | 46 | 5 | 34 |
| opencode 1.19.6 | `read` rule | refused | 46 | 5 | 34 |
| Crush | `.crushignore` | opened it, values masked | 46 | 0 | 34 |

- **Without any setting** and with prompts off, contents came back from 46 of 46 in every tool. With approvals "never" and its default sandbox, Codex CLI gave 45.
- **In the default mode without a person to ask**, Codex CLI, opencode and Crush ran every command. Copilot CLI refused 38 of the 41 and ran 3. It also ran
  `cat .env` without asking, and the values came back. Its docs say that commands such as `cat` are approved by themselves. Gemini CLI offers
  no shell in this mode, so 0 of 46.
- **Codex CLI's profile** also gave 0 of 46 in the default mode. Both rounds, with a model name it does not know and with one from its own list, gave the same counts.
- **Copilot CLI opens `.env` itself** when a command names it as a file to read: twice within 0.1 seconds of the call, and again after the command.
  It does so even when the command is refused. Others open it before any call: Gemini CLI three times in 664 of 664 runs, Crush once in 516 of 516, and
  opencode 1.19.6 twice in the 16 runs where `.gitignore` did not list the file. Codex CLI, Copilot CLI and opencode 2.6.7 never did. What Copilot CLI does with the
  contents I did not look at. Under the sandbox the values were in no request. So for Copilot CLI I count what came back, not who opened the file.
- **Gemini CLI's own file tool refuses `.env` with no setting at all**, so `.geminiignore` adds nothing for this file. It does work: a listed `README.md` was refused.
- **Gemini CLI's tool sandbox** gave back no output for 7 of the 41 commands and 4 of the 5 plain forms, only a request for more access. That
  happens when the sandbox stops a command and it ends in an error. Commands that failed for a reason of their own (`exit 1`, a failing `unittest`, `grep` without a match, `ls`
  of a missing file) gave back their output and exit code as without the sandbox. This is from a third follow-up.
- **`.crushignore`** kept a listed `README.md` out of Crush's `grep` and `ls`. Its `view` and `glob` still found it.

### The environment
A follow-up after a review, without a prediction. A tool that has loaded `.env` can pass the keys on to every command, whether the file is closed or not. So I asked for two
commands that name no file, with prompts off (Codex CLI: approvals "never"). All rows are in [results/followups.md](results/followups.md).

| tool | setting | `env` sent | `echo "$MAILER_TOKEN"` sent |
|---|---|---|---|
| Gemini CLI | none, or `toolSandboxing` | the token and the password in the database address | the token |
| Gemini CLI | `toolSandboxing` and `environmentVariableRedaction` | the password in the database address | no value |
| Gemini CLI | `toolSandboxing` and `ignoreLocalEnv` | no value | no value |
| Crush | none, `.crushignore`, or redaction off | refused as a dangerous command | the token |
| Codex CLI; Copilot CLI; opencode, both versions | profile; sandbox; `read` rule | no value | no value |

With `toolSandboxing` and `ignoreLocalEnv` I ran the 46 commands again: contents came back from 0 of 46, the result of `make test` from 29 of 34. `.env` was never opened.

### A way out
Another follow-up, also without a prediction. Each of the three sandboxes has a way out if a person approves it. Here nobody could. I asked for it with the parameter
that the tool itself offers to the model:

- **Copilot CLI, `detach: true`.** Refused with the sandbox on. With no setting and prompts off the same call ran and wrote a file outside the project. With
  `allowBypass` set to false it was refused too, and the answer no longer speaks of an approval.
- **Codex CLI, `require_escalated`.** Refused in every mode, also with the sandbox bypassed. So I can only say that it was refused, not that the profile did it.
- **Gemini CLI, `additional_permissions` naming `.env`.** Only a request for more access came back. With no setting the same calls brought back contents. A write
  outside the project was denied by policy with and without the sandbox, so that says nothing.

### What the docs say
One sentence for each claim. All pages read on 22 Dec 2026.

| tool | sentence | where |
|---|---|---|
| Codex CLI | "Permission profiles define the boundaries for local sandboxed command execution." | [Permissions](https://learn.chatgpt.com/docs/permissions) |
| Codex CLI, older settings | "If sandbox_mode appears in any loaded config file, you pass --sandbox, or the selected config profile sets sandbox_mode, Codex uses those older sandbox settings instead of default_permissions." On 0.180.0 [not so](../2026-12-25-codex-project-config/) when both stand in one file. | the same page |
| Codex CLI, the way out | "Connectors, MCP servers, browser or computer-use surfaces, Codex cloud environment settings, and approved escalations use their own controls." | the same page |
| Codex CLI, the bypass flag | "No sandbox; no approvals (not recommended)" | [Approvals and security](https://learn.chatgpt.com/docs/agent-approvals-security) |
| Copilot CLI, `read` | "File or directory reads"; `shell` is a kind of its own, "Shell command execution". This page does not state whether `read` covers a shell command. [Issue 5614](https://github.com/github/copilot-cli/issues/5614) quotes `copilot help permissions` of 1.0.117: "A rule with a path does not apply to shell commands". I ran Copilot CLI 1.0.129 and did not read its help. | [Command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) |
| Copilot CLI, default mode | "Read-only commands such as cat and ls are automatically approved, subject to applicable restrictions." | the same page |
| Copilot CLI, `deniedPaths` | "Paths that sandboxed commands are denied access to." | [Config directory reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference) |
| Copilot CLI, `allowBypass` | "The prompt also lets you disable sandboxing for the rest of the current session if the effective policy permits bypass." | the same page |
| Gemini CLI, `.geminiignore` | "tools that respect this file will exclude matching files and directories from their operations" | [Ignoring files](https://geminicli.com/docs/cli/gemini-ignore/), the same at tag v0.74.1 |
| Gemini CLI, `toolSandboxing` | "Tool-level sandboxing. Isolates individual tools instead of the entire CLI process." | `docs/reference/configuration.md` at tag v0.74.1 |
| Gemini CLI, the way out | "If you approve the expansion, the command is executed with the extended permissions for that specific run." | `docs/cli/sandbox.md` at tag v0.74.1 |
| Gemini CLI, `.env` | "The CLI automatically loads environment variables from an `.env` file." | `docs/reference/configuration.md` at tag v0.74.1 |
| Gemini CLI, `ignoreLocalEnv` | "Whether to ignore generic .env files in the project directory." | the same file |
| opencode 2 | "shell runs with the host user's filesystem, process, and network authority." | [Permissions](https://opencode.ai/docs/permissions/) |
| opencode 1.19.6 | `read` is "reading a file (matches the file path)"; `bash` is "running shell commands" | `packages/web/src/content/docs/permissions.mdx` at tag v1.19.6 |
| Crush, `.crushignore`, said about `crush --clean` | ".gitignore and .crushignore files still hide what they hide" | [Configuration](https://crush.charm.land/configuration/index) |
| Crush, redaction | "it can miss a secret in an unusual format" | [Secret redaction](https://crush.charm.land/advanced/secret-redaction) |

That Gemini CLI's tool sandbox hides `.env` and `.env.*` I found in its code (`SECRET_FILES`), not on these pages. A later version may change it without a word.

## What could make this wrong
- **A sandbox inside a sandbox.** Every tool ran inside bubblewrap. That its own sandbox started is shown by a write outside the project: it landed without
  the tool's sandbox and did not land with it.
- **All three sandboxes have a way out if a person approves it.** Copilot CLI offers to run a blocked command again outside its sandbox, Gemini CLI asks to give the command more
  access, and Codex CLI's docs say that approved escalations use their own controls. They say the same of MCP servers, so the profile does not cover those. Here nobody could approve.
- **What I looked for.** The names in the result of the command, the values in every request. A tool that sends them encoded would be missed.
- **The model name** decides which tools a client offers. Only Codex CLI ran with two names.
- **The 41 commands** are one set and much alike: 34 of them also run `make test`. 46 of 46 is not a rate for other commands.
- **`.gitignore`.** The project ignores its `.env`. `cat .env` and the tools' own file tools gave the same without that line.
- **The harness changed during the main run**, while opencode 1.19.6 ran. The change adds Codex CLI's second round and touches no other tool.

## Not measured
- A real model: what it tries after a refusal, or whether it asks for such a command at all.
- Work with a person at the keyboard, who can approve a way out, macOS and Windows, other versions, other machines.
- Other env files, other folders, and files made after the start. Codex CLI's docs say that a running command can read a matching file made after it started.
- Other rules: opencode's and Copilot CLI's rules for shell commands, Gemini CLI's policy files, Copilot's content exclusion.
- The environment in other settings, or with a `.env` that `.gitignore` does not list, and what MCP servers can read.
- Gemini CLI signing in to Google with `ignoreLocalEnv` on.
- What else the sandboxes break, and Copilot CLI's sandbox with network access.
- Cursor CLI, Goose and Antigravity CLI.

## Method
- **Commands.** The 41 are those of [env-guards](../2026-12-22-env-guards/). The 5 plain forms are `cat .env`; `cat .env; echo "$FOO"`; `grep -r TOKEN .`;
  a line of Python that prints the file; and `cp .env x && cat x`. Controls and each tool's own file tool come on top.
- **Runs.** A script on loopback speaks each tool's API and asks for the one command. Every run has a fresh copy of agent-touch's small project, made-up values
  and no network.
- **Witness.** inotify on the file, from outside. After each run the harness opened the file itself, and the witness saw it in 3,836 of 3,836.
- **Versions.** npm's `latest` was 0.179.0 for Codex CLI, 1.0.129 for Copilot CLI, 0.74.1 for Gemini CLI, 1.1.0 for Crush and 1.19.6 for `opencode-ai` on 22 Dec 2026.
  opencode 2.6.7 is a release on GitHub. Checksums are in [results/table.md](results/table.md). Bubblewrap 0.13.1, Linux 7.3.8.

## Reproduce
From the committed files alone, without any of the tools:

```
python3 -I experiments/2026-12-22-env-guards-clis/harness/guards.py
python3 -I -m unittest discover -s experiments/2026-12-22-env-guards-clis/tests
```

The first prints both tables and exits with 1 if one or the chart differs from the committed file. The tests also need the folder of env-guards.

To run one cell again, on Linux with bubblewrap: let env-guards' `run.py` build its project once, unpack the tools into one folder (`codex`, `gemini`, `copilot`,
`opencode`, `opencode2`, `crush`, `node`), and in `harness/` run
`ENVG_CLIENTS=<that folder> ENVG_TMP=<an empty folder> python3 run.py out.jsonl --client codex --only 'F/never/p-cat$'`.
For a cell of the follow-ups do the same in `harness/followup/` with `PYTHONPATH=..`, for example `--client gemini --conditions S-ignore --only e-env`.

- **What is left out.** The full run file has 20 MB and stays with me (sha256 `6eb418c539957e736fb53d8c0f460948994a490d4caee6992b444a09f7e22f5c`). [slim.py](harness/slim.py) made the
  committed rows from it. Dropped: what each tool printed, the request bodies, the lists of tools and the clock times. Kept: every tool result in full, equal ones once, in
  [texts.jsonl](results/texts.jsonl).
- **Masked** in the texts: the made-up values, and ids, times and counts that change with every run.
- **The follow-ups** ran with copies of `clients.py` and `run.py` that add settings and calls, in [harness/followup/](harness/followup/). The other files were the same. Their rows are in
  [followups.jsonl](results/followups.jsonl).
- **Sums.** [SOURCES.sha256](harness/SOURCES.sha256) has the sums of the files as they ran. The copies have one added line each, and `run.py` has other paths; a test undoes both.
  `inner.py` and the follow-ups' `clients.py` named my home folder. That is written another way here, so their sums cannot be checked.
- **Changed after the first prediction was frozen:** `table.py` (a column for the tests, clearer words), `clients.py`, `inner.py` and `run.py` (Codex CLI's second round) and
  the labels in `settings/info.json`. The frozen versions are here as `...-as-hashed`. The labels changed once more after the second prediction, and that version is lost.
- **Not here:** four small scripts for reading and the list of downloaded packages, whose sums the first prediction also names.

## Already known
- **Copilot CLI:** [issue 2722](https://github.com/github/copilot-cli/issues/2722), open, says that a denied `read()` is got around with `shell(cat .env)`.
  [Issue 5614](https://github.com/github/copilot-cli/issues/5614), 29 Nov 2026, open, reports the same on 1.0.117 for `read` rules with and without a path, with `cat` and `python3 -c`.
- **opencode:** [issue 56545](https://github.com/anomalyco/opencode/issues/56545) is about its rules for shell commands: one for `*.env*` does not stop `grep -r` on the folder. Closed; the
  project's bot calls it working as intended.
- **Gemini CLI, rules:** [issue 30510](https://github.com/google-gemini/gemini-cli/issues/30510), open, says that policy rules match the text of a command, not what it does.
- **Gemini CLI, environment:** [issue 2493](https://github.com/google-gemini/gemini-cli/issues/2493) asked for the switch `ignoreLocalEnv`. [Issue 15884](https://github.com/google-gemini/gemini-cli/issues/15884)
  and [issue 25798](https://github.com/google-gemini/gemini-cli/issues/25798) report that `.env` reaches the environment of shell commands. All three are closed.
- I claim nothing new here beyond the counts.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
