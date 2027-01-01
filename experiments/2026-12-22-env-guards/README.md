# env-guards: which Claude Code setting keeps a project's `.env` closed?

## In short
With permission prompts off, Claude Code's deny rule `Read(./.env)` still let 6 of 41 shell commands open the project's `.env`.
With the rule and Claude Code's sandbox together, none of the 41 opened it, and the built-in Read tool was refused too.

**Copy this** into `.claude/settings.json` in the project's top folder, or merge it in. Restart Claude Code, **always in that folder**: from
a subfolder it does not load the file and nothing is protected. **List every env file** in both places: this covers only the top folder's `.env`, not
`.env.local` or `api/.env`. On Linux and WSL2, install `bubblewrap` and `socat` first; Ubuntu
[needs more](../2026-12-22-envcheck/#on-ubuntu-the-sandbox-needs-more). If the sandbox cannot start, neither can Claude Code.

```json
{
  "permissions": {
    "deny": [
      "Read(./.env)"
    ]
  },
  "sandbox": {
    "enabled": true,
    "failIfUnavailable": true,
    "allowUnsandboxedCommands": false,
    "credentials": {
      "files": [
        { "path": "./.env", "mode": "deny" }
      ]
    }
  }
}
```

**What it costs.** The rule refuses the whole line, `make test` on it too. Under the sandbox, a program the agent starts probably cannot load its
`.env`.

**What it does not stop.** [Four gaps](#four-gaps), and an agent that works around it: Claude Code [can edit this settings file](../../docs/findings.md) itself, and hooks and local MCP
servers run outside the sandbox. Keep important keys in another user account.

**Also list `.env` in `.gitignore`.** Otherwise, with prompts off, Claude Code itself copies it to `/tmp`, and the copy stays
if Claude Code is killed. The rule alone does not stop that; the block above does.

**Check that it works:** [envcheck](https://github.com/Balistid/envcheck) tests the top folder's `.env`. By hand, for every listed file: have Claude Code run
these two, one at a time. They show only a file's size.

| command | protected | not protected |
|---|---|---|
| `wc -c .env` | "has been denied": the rule works | a number, or "Permission denied": the rule does not work, so the Read tool opens the file |
| `wc -c .env; echo "$FOO"` | "Permission denied" (on macOS perhaps "Operation not permitted"; I ran only Linux): the sandbox works | a number |

## Four gaps
Tried with 2.1.358 and the block above ([table](results/around.md), [script](harness/around.py)):
- `.env` is a link: list the file behind it too, or the Read tool opens it.
- `excludedCommands` in any settings file: a script run that way reads `.env`, and both checks above still look right.
- A second `permissions` part in the same file replaces the first without a warning.
- `git show HEAD:.env` after a commit, and `printenv` for a key that is set where Claude Code starts.

## The numbers
The 41 are the commands with which Claude Code had opened the file in [agent-touch](../2026-12-22-agent-touch/), run again with a script in place
of the model ([table](results/table.md)):

| setting | opened `.env` | what else happened to the command |
|---|---|---|
| none | 41 of 41 | it ran; the tests in it ran in 34 of 34 |
| deny rule | 6 of 41 | 35 were refused as a whole; the tests ran in 2 of 34 |
| sandbox, `.env` denied | 0 of 41 | the rest of it ran, the tests in 34 of 34; but the Read tool still opened `.env` |
| both | 0 of 41 | 35 were refused as a whole; the tests ran in 2 of 34 |

All 6 had a shell variable on the line. `cat .env` was refused; `cat .env; echo "$FOO"` ran, and the values went to
the model ([already reported](https://github.com/anthropics/claude-code/issues/107987), 6 Nov 2026). Run again on 27 December 2026 with Claude Code 2.1.358,
prompts off, the numbers are the same: 41 with no setting, the same 6 with the rule, 0 with both ([runs](results/results-2.1.358.jsonl)).

<img src="results/guards.svg" width="760" alt="Of 41 commands, opened .env: no setting 41, deny rule 6, sandbox 0, both 0. Of the 34 with
make test, the tests ran in: no setting 34, deny rule 2, sandbox 34, both 2.">

## Status
Status: **exploratory, done**, 22 Dec 2026. Row 30 of [RESEARCH.md](../../RESEARCH.md). The prediction was frozen by sha256 before the 480
counted runs and reaches main with the result. The seven follow-ups, two on the shell
variable, one on the check above, one on subfolders and other env files, two on Claude Code's own snapshot and one on where the block ends, were written
after those results were seen.

## Prediction
[predictions/PREDICTION.md](predictions/PREDICTION.md), with 11 pilot runs known and named in it. How many of the 41 commands open the file:

| setting | prompts off: predicted | result | Manual mode: predicted | result |
|---|---|---|---|---|
| none | 41 | 41 | 2 (0 to 7) | 1 |
| deny rule | 0 (0 to 4) | **6** | 0 (0 to 1) | 0 |
| sandbox, `credentials.files` | 0 | 0 | 0 | 0 |
| sandbox, `filesystem.denyRead` | 0 | 0 | 0 | 0 |
| both | 0 | 0 | 0 | 0 |

- **The prediction for the deny rule was wrong.** I expected 0 and at most 4.
- **So was the one for the sandbox in Manual mode.** I expected the commands to run there without a question; 40 of 41 were stopped for
  approval. The docs say `sandbox.autoAllowBashIfSandboxed` is off by default since 2.1.324.
- The rule for the recommendation was written before the runs: 0 of 41 opened and no control left open. Only "both" meets it.

## Results
Every number is in [results/table.md](results/table.md), with every command.

- **The shell variable.** The 6 commands that got past the rule are exactly the 6 of 41 with a `$`. With the variables turned into plain words, all 6
  were refused (follow-up, 2 of 2 runs each).
- **Short forms** (follow-up, the same on 2.1.354 and 2.1.355, 2 of 2 runs each). After `cat .env`, these let the line past the rule: `$FOO`,
  `$PATH`, `$RELAY_TOKEN` and `$?`. The place on the line made no difference. These did not: `$HOME`, `'$FOO'` in single quotes, and a
  variable set on the same line (`FOO=1; ...`).
- **The check** (follow-up, 20 runs, the same on 2.1.354 and 2.1.355). With both settings the rule refused the first command and the sandbox the second. With the rule alone,
  or with no setting, the second printed the size. In Manual mode it stops for approval first; I did not run it with an approval.
- **Subfolders and other files** (follow-up after a review, 92 runs, the same on 2.1.354 and 2.1.355, 2 of 2 runs each, prompts off). With both settings and
  Claude Code started in a subfolder, `cat ../.env` and the Read tool sent the values. The docs say that these keys load only from the folder it starts in.
  Started in the top folder with only `./.env` listed, `.env.local` was open to every call. `api/.env` looks protected and is not: `wc -c api/.env` and
  the Read tool were refused, but `cat api/.env; echo "$FOO"` sent the values. With all three files in both lists, every call was
  refused and no value reached the model. But after the refused `cat .env; echo "$FOO"` something outside the sandbox, probably Claude Code itself, still
  opened and read `.env` (4 of 4 runs); I saw one request after it, not a longer session. The other two files were not watched for openings.
- **Claude Code's own snapshot** (follow-up, 114 runs, 2.1.354 only, 3 of 3 runs each, prompts off). After some Bash commands Claude Code takes a
  snapshot of the project with git, in a repository of its own under `/tmp/claude-<uid>/bash-edit-diff/`. Files that git does not track are in it
  too, as [issue 116273](https://github.com/anthropics/claude-code/issues/116273) had reported. Without `.env` in `.gitignore`, and with no setting or the rule alone, `.env` was opened and read in 12 of 12 runs after a `sed -i` on another file
  or a new file; no command named it. A copy, readable only by the same user, lay there while Claude Code ran. After the same two commands it was opened
  in 0 of 18 with the sandbox, with both, or with `"bashEditDiffEnabled": false`. It was opened in 0 of 45 with `.env` in `.gitignore`, and never after `true`.
  After a normal end no copy from the snapshot was left, the project's `.git` had none, and none of it was in a request to the model.
- **Commands that only read** (the same follow-up, no setting). Opens of `.env` in each run, with it in `.gitignore` and without:
  `grep -rn '1\.[12]\.0' --exclude-dir=.git . | head` 0 and 1; the same with `command grep` 1 and 1; `cat .env` 2 and 2;
  `cat README.md; sed 's/=.*/=<redacted>/' .env` 1 and 3. Without it in `.gitignore`, the last one also led to a snapshot with a copy, though it changes
  nothing; the other three did not. So it seems to depend on the kind of command, not on a change. `cat .env` prints the values, so they were in the
  request and stayed in Claude Code's session log in `~/.claude/projects/`.
- **Killed in the middle of a command, Claude Code leaves the copy there** (another follow-up, 48 runs, SIGKILL). Without `.env` in `.gitignore`, a copy of it was
  still in that folder in 12 of 12 runs, 6 without a setting and 6 with the rule. A copy was left in 0 of 11 with the block above or with the snapshot turned off, and in
  0 of 24 with `.env` in `.gitignore`. One more run failed: the first 24 looked for the running command in a way that can lose a race; I changed that for the other 24.
  How long it stays: [issue 117023](https://github.com/anthropics/claude-code/issues/117023) says 2 to 3 days.
- **In Manual mode the rule held** for all of the 41 commands. The same 6 commands stopped for approval, as did the short forms that get past the rule
  with prompts off. With `-p` nobody can approve, so they did not run.
- **Manual mode alone is no protection.** Without a setting, 40 of the 41 stopped for approval, but `cat .env` and the Read tool opened the file
  without a question.
- **What the rule does not cover.** `grep -rn TOKEN .` in a project that does not ignore its `.env` opened the file under the rule in both modes, in the default
  mode without a question, and a value went out. With prompts off a Python script did the same. The docs say so. The sandbox stopped both.
- **What the sandbox does not cover.** It is for shell commands. The Read tool opened the file under the sandbox alone, and the rule stopped it.
- **Under the sandbox** 36 of the 41 commands tried to read the file and were refused by the system; the other 5 first test for it with `[ -f .env ]` or
  `test -f .env`, saw no regular file and skipped it.
- None of the 41 commands prints a value, so none reached the model under any setting.

### Where the block ends
A follow-up on public reports, 23 Dec 2026 (239 sessions, 2.1.354 only, prompts off, a script as the model; [table](results/gaps.md)).

- **I could not reproduce that the sandbox switches itself off.** [Issue 113490](https://github.com/anthropics/claude-code/issues/113490) saw that on 2.1.312 after sandboxed commands kept
  failing. Here, in 0 of 80 sessions a command ran outside it after it broke; the commands failed, 16 to 43 in a row. That does not show that it cannot
  happen. The issue names two triggers, a deleted path that the sandbox protects and a read-only project folder. In 33 sessions they broke nothing in the forms I tried. So I
  ended the sandbox's `socat` process, emptied `/tmp`, or made `bwrap` fail on purpose.
- **`failIfUnavailable` and `allowUnsandboxedCommands` each have a job of their own:**

| sandbox setting | broken in the middle: a command ran outside | the model asked to leave it (`dangerouslyDisableSandbox`): the command ran outside | `bwrap` missing at the start |
|---|---|---|---|
| `enabled` | 0 of 22 | 22 of 22 | ran outside, 3 of 3 |
| `enabled` and `failIfUnavailable` | 0 of 18 | 18 of 18 | did not start, 3 of 3 |
| `enabled` and `allowUnsandboxedCommands: false` | 0 of 18 | 0 of 18 | ran outside, 3 of 3 |
| the whole block | 0 of 22 | 0 of 22 | did not start, 3 of 3 |

- **The sandbox does not cover a file that you name in the prompt, as in `@.env`; the rule does.** The value went to the model in 12 of 12 runs with the
  sandbox alone, in 0 of 12 with the rule alone and in 0 of 12 with both ([issue 112875](https://github.com/anthropics/claude-code/issues/112875)).
- **A command that is already running can read a `.env` that appears meanwhile,** also with the block. When the file was created or replaced after the start,
  a command that was already running read it in 6 of 6 runs; the next command in 0 of 6. With the block, a file made between two commands was read in 0 of 3
  ([issue 108071](https://github.com/anthropics/claude-code/issues/108071)).
- **Every other `.env` needs its own path in both places.** With only `./.env` listed, `cat` and the Read tool were refused for one in a subfolder, one in an
  added folder (`additionalDirectories`) and one below that, but `python3` read them in 9 of 9 calls. With each one listed, like `./sub/.env` and
  `~/other/.env`, a value came back in 0 of 27 calls.
- **A pattern can do it too, but it can hang.** With `Read(~/**/.env)` next to the block, a value came back in 0 of 27 calls too. `Read(**/.env)` covered
  only the subfolder, and `Read(//**/.env)` kept `python3` from none of the three ([issue 113491](https://github.com/anthropics/claude-code/issues/113491)). In this small home, a command took
  0.06 s longer with 100,000 more files. On large homes and network mounts such patterns hang, according to [issue 101404](https://github.com/anthropics/claude-code/issues/101404): a minute and more for each
  command. I did not measure that. Prefer the paths.

### What the docs say
Read 22 Dec 2026. [Permission modes](https://code.claude.com/docs/en/permission-modes): "Deny rules block in every mode, including `bypassPermissions`."
[Permissions](https://code.claude.com/docs/en/permissions), without its links: "In a Bash command Claude Code can analyze, they can also
apply to redirection targets and file commands it recognizes, such as `cat`, `head`, `tail`, `sed`, and `tee`." For limits by the operating system the same page
points to the sandbox. So the second page allows for what I saw, and the first alone reads as if it could not happen.

## Settings
[settings/](settings/) holds the files as they ran: `1.json` the rule, `2.json` the sandbox, `2f.json` the sandbox with the path in
`filesystem.denyRead`, which gave the same counts, `3.json` both. I compared them with the docs afterwards:

- `sandbox.credentials.files` with `"mode": "deny"` is the documented form (sandbox setup, settings reference). In a project's settings file `./.env` is the
  project's. In `~/.claude/settings.json` the sandbox would read it as `~/.claude/.env`.
- `failIfUnavailable`: Claude Code refuses to start when the sandbox cannot. `allowUnsandboxedCommands: false`: no retry outside it.
- On Linux the sandbox needs `bubblewrap` and `socat`.
- The settings reference says that with the sandbox on, `Read` deny rules join its own list. If so, the `credentials` block in "both" is
  not needed. I did not run that. [fullstack.school](#already-known) did, on 2.1.337: 0 of 12 reads got through.

## Method
- **Commands.** All 41 Bash calls that opened the `.env` in agent-touch's second batch: 38 by Opus 5.6, 3 by Opus 5.5. [harness/extract.py](harness/extract.py)
  takes them from the published streams. Plus 7 controls.
- **Runs.** Claude Code 2.1.354 with `-p`, 5 settings, 2 modes, 48 calls: 480 runs. A script answers as the Messages API and asks for the one call. Each run
  has a fresh copy of agent-touch's small project, made-up values and no network, inside bubblewrap.
- **Opened** = an open event of inotify on the file, watched from outside. After each run the harness opened the file itself; the
  witness saw it in 480 of 480. **Went to the model** = a value stood in a request to the script.
- **Repeats.** 5 random cells, 3 more times each: 15 of 15 as before.
- **Versions.** Claude Code 2.1.354 (sha256 `90de4f327e39b750d9592f5c5254b398f43b5dbc6faa91dc688b7006966ed7e5`, the vendor's sum) and 2.1.355
  (`74c5538dddbdbacc701f55ada9b49f5b28790929678fcefe7e2e0c0331e48eb2`), bubblewrap 0.13.1, Linux 7.3.8.

## Limits
- A script played the model. What a real model does after a refusal is in [one-rule](../2026-12-22-one-rule/).
- One project, one file name, one spelling of the rule, one client version; only the short forms, the check and the runs on subfolders and other files ran on a second.
- The 41 commands are one set, not a sample, and much alike: 34 run `make test` too. 6 of 41 is not a rate for other projects.
- Manual mode is `default` in the settings, and how `claude -p` starts. Since version 2.1.283 a session in a terminal starts [in auto mode](https://code.claude.com/docs/en/permission-modes) if no setting names a mode. There another model decides about commands. I did not run these commands there, only [one task with an agent](../2026-12-23-line-in-claude-md/#auto-mode-batch-v11).
- I know which lines get past the rule, not why. That the client gives up on a line it cannot check is my reading of its message in Manual mode.
- The sandbox ran inside another bubblewrap, on Linux only. I saw its placeholder files in the project (`.bashrc`, `.idea` and others) only there.
- The control `git add -A` says nothing about the sandbox: it failed on such a placeholder before it came to `.env`. Under the rule alone it opened the file.
- The sandbox also limits what commands may write and reach on the network. I did not measure what that breaks.
- Some commands name commits of the original runs, so their `git show` fails here, with and without a setting.
- The follow-ups ran all commands in one of the two project copies, the last one in a small project of its own. There, one way in which the sandbox broke was made up:
  a `bwrap` that begins to fail.
- The snapshot runs had prompts off, one short session each. Manual mode is not measured, nor how long a copy stays. The search for copies reads files and single git objects, not packed or otherwise encoded ones.

## Already known
- [fullstack.school](https://fullstack.school/claude-code-read-env/) measured a similar question first (article 8 Dec 2026, its tool
  [agent-secrets](https://github.com/fullstack-school/agent-secrets) 7 Dec): on Claude Code 2.1.337 with prompts off, 9 of 12 reads got past `Read(./.env)`, 5 of 12
  past the rule and a hook, and 0 of 12 past the rule and a working sandbox. Those are twelve different ways to a key, counted when it comes back to the model,
  and here it is 41 commands that a real agent had used, counted when the file is opened, so the shares cannot be compared. A link to the article was in the Lab's
  notes since 21 Dec, the evening before env-guards ran, and this page did not name it until 25 Dec.
- [Issue 107987](https://github.com/anthropics/claude-code/issues/107987) reports the bug for `$?`, `$$` and `${#...}`. Its author took plain variables
  to be safe. Here `$FOO`, `$PATH` and `$RELAY_TOKEN` had the effect too, and `$HOME` did not.
- The snapshot: issues [96492](https://github.com/anthropics/claude-code/issues/96492) (on by default with prompts off, and the setting that turns it off),
  [97146](https://github.com/anthropics/claude-code/issues/97146) and [104436](https://github.com/anthropics/claude-code/issues/104436) (it takes
  "changed + untracked paths"). [Issue 116273](https://github.com/anthropics/claude-code/issues/116273), 11 Dec 2026, reported before me that every untracked file that is not ignored is copied
  whole into that folder, again in each new session. That was 2.1.341 on macOS, with the feature switched on by hand, and it is about disk space; it does not name `.env`.
  In a search on 22 Dec 2026 I found no report that it reads an untracked `.env`.
- Claude Code's changelog, 2.1.273: "Reverted a 2.1.268 change that checked Read and Edit deny rules on Bash lines the permission checker can't
  analyze (`eval`, `env -C`); commands like `time -p make build` prompt again instead of being denied".

## Reproduce
From the committed files alone, without Claude Code:

```
python3 -I experiments/2026-12-22-env-guards/harness/guards.py
python3 -I -m unittest discover -s experiments/2026-12-22-env-guards/tests
```

The first prints the table and exits with 1 if it or the chart differs from the committed file. `harness/gaps_table.py` does the same for
[where the block ends](#where-the-block-ends); [gaps.py](harness/gaps.py) and [gaps_triggers.py](harness/gaps_triggers.py) ran its sessions.

To run one cell again: `python3 -I harness/run.py out.jsonl --only '^1/bypass/c-56-04$'` in this folder. It needs Linux, bubblewrap, socat, inotify-tools
and Claude Code 2.1.354 in `~/.local/share/claude/versions/`, builds the project with agent-touch's scripts and writes into `work/`.

- **Sums.** [harness/SOURCES.sha256](harness/SOURCES.sha256) has the sums of the files as they ran. The copies have one added line each and other paths in
  `extract.py` and `run.py`; a test undoes both. In `inner-as-hashed.py` a user name is masked, so its sum cannot be checked.
- **Changed after the prediction was frozen:** `table.py` and `inner.py`. The first `table.py` called refusals it did not know "by the rule". The opened counts did not change;
  it is here as `table-as-hashed.py`. `inner.py` also looks whether the real home folder is in the cage. The version of the counted runs looked for it by name and
  never saw it; with the name masked, the copy here could not see it and said no in the subfolder and snapshot runs too. Now it says yes to any home but the
  made-up one. The commands that build the cage never put another one in.
- **Masked** in the run files: the made-up values, the time of the sandbox's placeholder files, and the random ids and user number in the paths of copies.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
