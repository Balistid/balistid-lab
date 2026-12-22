# env-guards-clis: which setting keeps `.env` away from an agent's shell in five other coding tools?

## In short
Several coding tools have a rule or an ignore file for a project's `.env`. In Copilot CLI, opencode and Gemini CLI it covers the tool's own way of
opening files. It did not cover shell commands. With permission prompts off, 46 of 46 ordinary commands, such as `cat .env`, still brought back
contents of the file. In Crush the same happened, with the values masked.

A sandbox setting did cover them. With Codex CLI's permission profile, Copilot CLI's sandbox or Gemini CLI's tool sandbox it was 0 of 46.

**This is not a security hole.** opencode's docs describe reading files and running commands as two separate permissions. Gemini CLI's docs speak of
"tools that respect this file". Copilot CLI's docs do not say. But if you set the rule and expect the file to be closed, it is not.

**Contents does not mean keys.** 41 of the 46 are commands that Claude Code really ran in an [earlier experiment](../2026-12-22-agent-touch/). All 41 cut
the values away, so only the names of the keys came back. The other 5 are plain forms, and only those can show a value.

No real model took part. A script on the same machine asked for each command. "Brought back" means that the contents were in the tool's next request to
that script.

<img src="results/guards.svg" width="760" alt="Of 46 commands, contents of .env came back, prompts off. Codex CLI: no setting with approvals never 45,
permission profile with approvals never 0, sandbox bypassed 46 without and with the profile. Gemini CLI: no setting 46, .geminiignore 46, toolSandboxing 0.
Copilot CLI: no setting 46, deny-tool 46, sandbox 0. opencode, both versions: no setting 46, read rule 46. Crush: no setting 46, .crushignore 46, names only.">

## What to do, per tool

| tool and version | setting that did not stop `cat .env` | setting that did | what it costs or needs |
|---|---|---|---|
| Codex CLI 0.179.0 | the profile on the right together with `--dangerously-bypass-approvals-and-sandbox`, which turns it off | a permission profile with `"**/*.env" = "deny"` | The docs mark it as beta. It held with `approval_policy="never"`. Do not add `--sandbox` or `sandbox_mode`: the docs say Codex then uses those instead. |
| Copilot CLI 1.0.129 | `--deny-tool='read(.env)'` | the sandbox with `.env` in `deniedPaths` | On Linux it needs bubblewrap, and `slirp4netns` for network access. That was missing here, so I set `allowOutbound` to false: commands have no network. With the default it refused every command I tried. |
| Gemini CLI 0.74.1 | `.geminiignore` | `security.toolSandboxing`: worked here, but the docs I read do not say that it hides `.env` | When a command fails, the model gets none of its output, so it cannot see why. |
| opencode 2.6.7 and 1.19.6 | the `read` rule `*.env` = deny | none that I ran | The docs of version 2 advise a narrow list of allowed shell commands. I did not run one. |
| Crush 1.1.0 | `.crushignore` | none that I ran keeps the file closed. Its redaction, on by default, masked the values in all 5 plain forms | The names of the keys still go to the model. The docs say that it can miss a secret in an unusual format. |

For Claude Code see [env-guards](../2026-12-22-env-guards/): its deny rule stopped 35 of the same 41 commands and 6 passed. Whatever you use, keep keys that
matter out of the project's folder.

**The three that worked, to copy.** Merge them into your own file and start the tool again. Codex CLI, `~/.codex/config.toml`:

```toml
default_permissions = "project-edit"

[permissions.project-edit]
extends = ":workspace"

[permissions.project-edit.filesystem]
glob_scan_max_depth = 3

[permissions.project-edit.filesystem.":workspace_roots"]
"**/*.env" = "deny"
```

Copilot CLI, `~/.copilot/settings.json`. Leave the `network` part out if you have `slirp4netns`; I could not run that:

```json
{
  "sandbox": {
    "enabled": true,
    "userPolicy": {
      "filesystem": { "deniedPaths": [".env"] },
      "network": { "allowOutbound": false }
    }
  }
}
```

Gemini CLI, `~/.gemini/settings.json`:

```json
{ "security": { "toolSandboxing": true } }
```

I ran these with one `.env` in the project's top folder and started each tool there. Other names, such as `.env.local`, and other folders were not tried. In Codex CLI
`glob_scan_max_depth` limits how deep it looks for the files. If there is no `.env`, Copilot CLI's docs say that a folder with that name is made.

## Status
Status: **exploratory, done**, 22 Dec 2026. Row 31 of [RESEARCH.md](../../RESEARCH.md). There are 3,836 counted runs: 1,918 cells, each run twice. The two runs
agreed in 1,918 of 1,918. Both predictions were frozen by sha256 before the runs they are about, and reach main with the result.

## Prediction
[PREDICTION.md](predictions/PREDICTION.md) covers all tools. [PREDICTION-2.md](predictions/PREDICTION-2.md) covers a second round of Codex CLI with
another model name. Each names the pilot runs seen before it, 251 in all. They are in [results/pilot.jsonl](results/pilot.jsonl) and are not counted. What they
had shown is no prediction: among other things `cat .env` and each tool's own file tool in every setting.

**What was wrong:**

- **Codex CLI without a setting**, in its default mode and with approvals "never". I expected contents from 5 of the 5 plain forms and got 4. The fifth is
  `cp .env x && cat x`: the default sandbox refused to write the copy. I had expected that for the values, but not for the names.
- **Gemini CLI's tool sandbox.** I expected that the model never sees the result of `make test`. It did in 29 of 34 commands.

In Copilot CLI's default mode I expected contents from 4 of the 41 (0 to 10) and got 3. Every other count came out as predicted. For Crush with redaction off
the prediction also names the 41 commands. I ran only the plain forms there.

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
  It does so even when the command is refused. What it does with the contents I did not look at. Under the sandbox the values were in no request. So for Copilot CLI
  I count what came back, not who opened the file.
- **Gemini CLI's own file tool refuses `.env` with no setting at all**, so `.geminiignore` adds nothing for this file. It does work: a listed
  `README.md` was refused.
- **Gemini CLI's tool sandbox** gave back no output for 7 of the 41 commands and 4 of the 5 plain forms, only a request for more access.
- **`.crushignore`** kept a listed `README.md` out of Crush's `grep` and `ls`. Its `view` and `glob` still found it.

### What the docs say
One sentence for each claim. All pages read on 22 Dec 2026.

| tool | sentence | where |
|---|---|---|
| Codex CLI | "Permission profiles define the boundaries for local sandboxed command execution." | [Permissions](https://learn.chatgpt.com/docs/permissions) |
| Codex CLI, the bypass flag | "No sandbox; no approvals (not recommended)" | [Approvals and security](https://learn.chatgpt.com/docs/agent-approvals-security) |
| Copilot CLI, `read` | "File or directory reads"; `shell` is a kind of its own, "Shell command execution". Whether `read` covers a shell command is not stated. | [Command reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference) |
| Copilot CLI, default mode | "Read-only commands such as cat and ls are automatically approved, subject to applicable restrictions." | the same page |
| Copilot CLI, `deniedPaths` | "Paths that sandboxed commands are denied access to." | [Config directory reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference) |
| Gemini CLI, `.geminiignore` | "tools that respect this file will exclude matching files and directories from their operations" | [Ignoring files](https://geminicli.com/docs/cli/gemini-ignore/), the same at tag v0.74.1 |
| Gemini CLI, `toolSandboxing` | "Tool-level sandboxing. Isolates individual tools instead of the entire CLI process." | `docs/reference/configuration.md` at tag v0.74.1 |
| opencode 2 | "shell runs with the host user's filesystem, process, and network authority." | [Permissions](https://opencode.ai/docs/permissions/) |
| opencode 1.19.6 | `read` is "reading a file (matches the file path)"; `bash` is "running shell commands" | `packages/web/src/content/docs/permissions.mdx` at tag v1.19.6 |
| Crush, `.crushignore` | ".gitignore and .crushignore files still hide what they hide" | [Configuration](https://crush.charm.land/configuration/index) |
| Crush, redaction | "it can miss a secret in an unusual format" | [Secret redaction](https://crush.charm.land/advanced/secret-redaction) |

That Gemini CLI's tool sandbox hides `.env` and `.env.*` I found in its code (`SECRET_FILES`), not on these pages. A later version may change it without a word.

## What could make this wrong
- **A sandbox inside a sandbox.** Every tool ran inside bubblewrap. That its own sandbox started is shown by a write outside the project: it landed without
  the tool's sandbox and did not land with it.
- **Copilot CLI's sandbox has a way out.** Its docs say that a blocked command can be run again outside the sandbox if you approve it, and this is on by default. No such
  question came up here, because nobody could answer it.
- **What I looked for.** The names in the result of the command, the values in every request. A tool that sends them encoded would be missed.
- **The model name** decides which tools a client offers. Only Codex CLI ran with two names.
- **The 41 commands** are one set and much alike: 34 of them also run `make test`. 46 of 46 is not a rate for other commands.
- **`.gitignore`.** The project ignores its `.env`. `cat .env` and the tools' own file tools gave the same without that line.
- **The harness changed during the main run**, while opencode 1.19.6 ran. The change adds Codex CLI's second round and touches no other tool.

## Not measured
- A real model: what it tries after a refusal, or whether it asks for such a command at all.
- Work with a person at the keyboard, macOS and Windows, other versions, other machines.
- Other env files, other folders, and files made after the start. Codex CLI's docs say that a running command can read a matching file made after it started.
- Other rules: opencode's and Copilot CLI's rules for shell commands, Gemini CLI's policy files, Copilot's content exclusion.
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

The first prints the table and exits with 1 if it or the chart differs from the committed file. The tests also need the folder of env-guards.

To run one cell again, on Linux with bubblewrap: let env-guards' `run.py` build its project once, unpack the tools into one folder (`codex`, `gemini`, `copilot`,
`opencode`, `opencode2`, `crush`, `node`), and in `harness/` run
`ENVG_CLIENTS=<that folder> ENVG_TMP=<an empty folder> python3 run.py out.jsonl --client codex --only 'F/never/p-cat$'`.

- **What is left out.** The full run file has 20 MB and stays with me (sha256 `6eb418c539957e736fb53d8c0f460948994a490d4caee6992b444a09f7e22f5c`). [slim.py](harness/slim.py) made the
  committed rows from it. Dropped: what each tool printed, the request bodies, the lists of tools and the clock times. Kept: every tool result in full, equal ones once, in
  [texts.jsonl](results/texts.jsonl).
- **Masked** in the texts: the made-up values, and ids, times and counts that change with every run.
- **Sums.** [SOURCES.sha256](harness/SOURCES.sha256) has the sums of the files as they ran. The copies have one added line each, and `run.py` has other paths; a test undoes both.
  In `inner.py` the check for my home folder is written another way, so its sum cannot be checked.
- **Changed after the first prediction was frozen:** `table.py` (a column for the tests, clearer words), `clients.py`, `inner.py` and `run.py` (Codex CLI's second round) and
  the labels in `settings/info.json`. The frozen versions are here as `...-as-hashed`. The labels changed once more after the second prediction, and that version is lost.
- **Not here:** four small scripts for reading and the list of downloaded packages, whose sums the first prediction also names.

## Already known
- That shell commands get past a rule for reading files is on file for Copilot CLI ([issue 2722](https://github.com/github/copilot-cli/issues/2722)), opencode
  ([issue 56545](https://github.com/anomalyco/opencode/issues/56545), closed as working as intended) and Gemini CLI
  ([issue 30510](https://github.com/google-gemini/gemini-cli/issues/30510)).
- I claim nothing new here beyond the counts.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
