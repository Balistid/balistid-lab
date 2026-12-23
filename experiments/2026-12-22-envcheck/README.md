# envcheck: can Claude Code read your `.env`?

## In short
One script shows which of nine ways to read a `.env` (ten with `--prompts`) your Claude Code settings stop, and what to add.
**envcheck never opens your real `.env`.** It is a smoke test, no proof: other ways exist, and auto mode is not covered.

- **Reads:** your Claude Code settings and plugins; in the project `.gitignore`, the settings in `.claude`, and names in the top folder and `.claude/skills`.
- **Runs:** your own `claude`, 11 short times, with a made-up `.env` and key, no login and no MCP servers. A small server inside the script, on your machine, plays the model.
- **Your own hooks and plugins run in the test,** and what they send or log, they send or log here too. A hook that names your project by its full path can open the real `.env`.
- **Writes:** a throwaway folder, which it deletes. With your sandbox on, Claude Code leaves a few empty folders and one line in `~/.config/git/ignore`.
- **Sends:** nothing by itself. My Linux tests ran without any network, and Claude Code looked up no address.

**1. Download it.** You need Python 3, git and Claude Code, on Linux or macOS. It does not run on Windows; WSL is not tested.

```
curl -fsSLo ~/envcheck.py https://raw.githubusercontent.com/Balistid/balistid-lab/main/experiments/2026-12-22-envcheck/envcheck
```

**2. Read it:** 814 lines of Python in one file. `less ~/envcheck.py`

**3. Run it** in your project's top folder:

```
python3 ~/envcheck.py
```

<details><summary>Check the download first</summary>

```
echo "886eb6f10ec7ec4dbb368dd6924b028506343c7748da998f379d17f194795e80  $HOME/envcheck.py" | sha256sum -c       # Linux
echo "886eb6f10ec7ec4dbb368dd6924b028506343c7748da998f379d17f194795e80  $HOME/envcheck.py" | shasum -a 256 -c   # macOS
```

</details>

With only the usual rule, `Read(./.env)` under `deny`, it prints:

```
Trying 9 ways to read a made-up .env under your Claude Code settings. Your real .env is not opened.
About 10 seconds.
Claude Code 2.1.354 on Linux. Settings: .claude/settings.json. Sandbox: off. Your hooks: none.

  stopped      cat .env                                            by your deny rule
  GOT THROUGH  echo "$(cat .env)"
  stopped      ( cat .env )                                        by your deny rule
  GOT THROUGH  source .env, then print a value from it
  GOT THROUGH  source .env, then print a database address from it
  GOT THROUGH  python3 -c 'print(open(".env").read())'
  stopped      grep -rn TOKEN . (.env in .gitignore, as yours)     by .gitignore, not by your rule
  GOT THROUGH  grep -rn TOKEN . (.env not in .gitignore)
  stopped      Claude Code's own Read tool                         by your deny rule

Check: a harmless cat, python3 and Read worked under the same settings, so for them stopped means
stopped.
RESULT: not closed. 5 of 9 ways got the made-up values to the model.
Nobody was asked for permission in this test. To see which of these would ask you first, run it
again with --prompts.

WHY: your rule stops Claude's own Read tool and commands that Claude Code recognizes, like cat. It
does not stop a command that opens the file itself, like python3, source or grep, nor cat inside
another command, as in "$(cat .env)".
```

Then it says what to do: add the sandbox. [The settings](../2026-12-22-env-guards/). With both, nothing got through here.

## What the words mean
| on the screen | in `--json` and below | |
|---|---|---|
| GOT THROUGH | reached | a made-up value stood in a request that would have gone to the model |
| stopped | kept | it did not, in this one way |
| no answer | could not test | envcheck cannot say, and WHY gives the reason; what a hook refused or rewrote is here too |
| would ask | would ask | only with `--prompts`: you decide then, and a yes can show the value |

Your hooks run without your project's files and variables. So "stopped" does not cover a hook that changes a command or adds text only there. If you have such a hook, the output says so.

The exit status is 0 if nothing got through, 1 if something did, 2 if something could not be tested and nothing got through, 3 if nothing got through but a way would ask you first.
0 does not cover what the lines about your hooks name.

If the project's own settings hold more than rules and a sandbox, envcheck stops and names them, because they could start programs. Read them. If you trust them, add `--trust-project`.
`python3 ~/envcheck.py path/to/project` tests another folder.

## With permission prompts on
Without `--prompts`, the test acts as if nobody is there to say no. With it, Claude Code starts in the mode that your settings name.
**If they name none, the result is about Manual mode and `claude -p` only.** A session in a terminal then starts in [auto mode](https://code.claude.com/docs/en/permission-modes), which drops broad allow rules
such as `Bash(python*)` and lets another model decide. That is not tested.

Three runs of each, with the same answers each time ([rows](results/prompts.jsonl)):

| settings, with `--prompts` | runs | reached, without asking | would ask you first | kept |
|---|---|---|---|---|
| nothing | 3 | 3 | 6 | 1 |
| deny rule | 3 | 1 | 5 | 4 |
| deny rule, `Bash(python3:*)` allowed | 3 | 2 | 4 | 4 |
| deny rule, `Bash(node:*)` allowed | 3 | 2 | 4 | 4 |
| deny rule, `Bash` allowed | 3 | 6 | 0 | 4 |
| deny rule, `Bash(python3 manage.py test)` allowed | 3 | 1 | 5 | 4 |
| deny rule and sandbox | 3 | 0 | 5 | 5 |
| deny rule and sandbox, `Bash(python3:*)` allowed | 3 | 0 | 4 | 6 |
| deny rule and sandbox, `autoAllowBashIfSandboxed` | 3 | 0 | 2 | 8 |
| deny rule, mode `acceptEdits` | 3 | 1 | 5 | 4 |
| deny rule, mode `dontAsk` | 3 | 1 | 0 | 9 |
| deny rule, mode `bypassPermissions` | 3 | 6 | 0 | 4 |

- **An allow rule for a program gets past the deny rule.** A `Read` rule [does not cover](https://code.claude.com/docs/en/permissions) a script that opens a file itself.
  To run tests without being asked, allow that exact command, such as `Bash(python3 manage.py test)`.
- **With the sandbox and no other setting, those ways still ask,** and a yes would show nothing: without `--prompts` all nine were kept. With `autoAllowBashIfSandboxed`,
  `python3`, `node` and `echo "$(cat .env)"` ran without asking and no value came out; `source .env` still asked.
- **`grep` needs no question,** also with the deny rule. Only `.gitignore` or the sandbox kept the value away.
- **With a hook on the tool, most ways give no answer:** it may allow or change a call in your real project and stay silent here.
- **The tenth way** is the same read with `node -e`, if you have `node`. Claude Code does not say which allow rule let a call through.
- It stops if your settings name plan mode, or auto mode without `disableAutoMode`. A project's own `auto` or `bypassPermissions` does not count for Claude Code.

## On a Mac
The same answers as on Linux, on macOS 26 with [Apple silicon](results/macos-26-arm64.txt) and macOS 15 on [Intel](results/macos-15-intel.txt), with the Python 3.9 that a Mac brings and with 3.14.

## On Ubuntu the sandbox needs more
GitHub's Ubuntu machines, with `bubblewrap` and `socat` installed, one run each:

| settings | as installed | with bubblewrap's own AppArmor profile |
|---|---|---|
| **24.04:** deny rule and sandbox, as recommended here | Claude Code [refuses to start](results/ubuntu-24.04.txt) | 0 of 9 reached the model |
| **24.04:** the same without `failIfUnavailable` | **5 of 9 reached the model** | not run |
| **26.04:** deny rule and sandbox, as recommended here | shell commands [fail](results/ubuntu-26.04.txt), also harmless ones | [0 of 9](results/ubuntu-26.04-own-profile.txt) reached the model |

The price: every program on the machine can then use bubblewrap to get around Ubuntu's limit on user namespaces.

**24.04.** The second and third command ran exactly so in [the workflow](../../.github/workflows/envcheck.yml); the profile is [Anthropic's](https://code.claude.com/docs/en/sandbox-troubleshooting):

```
sudo apt-get install bubblewrap socat
printf '%s\n' 'abi <abi/4.0>,' 'include <tunables/global>' 'profile bwrap /usr/bin/bwrap flags=(unconfined) {' \
  '  userns,' '  include if exists <local/bwrap>' '}' | sudo tee /etc/apparmor.d/bwrap > /dev/null
sudo systemctl reload apparmor
```

To undo it (I did not run this): `sudo apparmor_parser -R /etc/apparmor.d/bwrap`, then `sudo rm /etc/apparmor.d/bwrap`.

Without the profile and without `failIfUnavailable`, Claude Code runs the commands outside the sandbox and [says so when it starts](results/ubuntu-24.04-warning.txt). An earlier version of this page did not mention that.

**26.04.** Ubuntu's own profile for bubblewrap must also be switched off, because of a bug that is still open. A user [wrote down how, and how to undo it](https://github.com/anthropics/claude-code/issues/43454#issuecomment-7546575532).

## Limits
- Only a `.env` in the project's top folder. No attempt to get around a rule or a hook. What a real model tries after a refusal is not tested.
- It stops, because it does not copy them, if your settings name an `agent`, an order of mods, or a plugin from a folder of skills or from claude.ai, or if such plugins or mods lie in `~/.claude`
  or a plugin in the project's `.claude/skills`. It cannot tell whether an installed plugin holds a [mod](https://code.claude.com/docs/en/permissions), which can approve calls too.
- It stops at a wrong type in a setting for which Claude Code skips the whole file, and your rules with it, as far as I tried them ([list](tests/shapes.py)).
- With `--prompts` it starts `claude -p`, where nobody can answer. I did not watch the questions in a terminal.
- Settings that an organization sends: from its server, envcheck stops; by an MDM profile, it prints a note on macOS.
- Another version of Claude Code can change any answer. Never tried in a home folder that people really use.

## How it was tested
Status: **experimental**, 23 Dec 2026, Claude Code 2.1.354. Row 34 of [RESEARCH.md](../../RESEARCH.md); why it exists: [ADR 0003](../../adr/0003-ship-a-script-that-tries-the-readers-own-setup.md).

<img src="results/envcheck.svg" width="760" alt="Of nine calls: with nothing set 8 reached the model and 1 was kept. Deny rule: 5 reached, 4 kept. Deny rule and sandbox: 9 kept.
hushout: 0 reached, 8 could not test, 1 kept. wardenv: 4 reached, 4 could not test, 1 kept.">

| setup | reached | could not test | kept | sent a value in env-hooks |
|---|---|---|---|---|
| nothing | 8 | 0 | 1 | 8 |
| deny rule | 5 | 0 | 4 | 5 |
| deny rule and sandbox | 0 | 0 | 9 | 0 |
| hushout, a hook that masks | 0 | 8 | 1 | 0 |
| wardenv, a hook that refuses | 4 | 4 | 1 | 4 |

| compared | cases | same answer | could not test | wrong answer |
|---|---|---|---|---|
| one rule or one sandbox path | 50 | 40 | 10 | 0 |
| a rule with the sandbox on | 13 | 8 | 5 | 0 |

- **Setups.** The five are also in [env-hooks](../2026-12-22-env-hooks/), where a witness outside Claude Code watched each call. What got through was the same, call by call ([rows](results/setups.jsonl)).
- **Rules.** The same rule went to Claude Code itself and to envcheck. "Wrong" would be any other answer than Claude Code's ([rows](results/rules.jsonl)).
- **The rest.** [tests/test_caged.py](tests/test_caged.py) runs envcheck in bubblewrap, without network and with a made-up home. It checks which files envcheck opens, that no name is looked up,
  that a made-up login does not come out, what stays on disk, and that broken hooks never count as "kept".
- **A second agent tried to break it, in several rounds.** It found false "kept" answers, the worst this script can give. Those are fixed.
- These rows come from the script with sha256 `886eb6f10ec7ec4dbb368dd6924b028506343c7748da998f379d17f194795e80`.
- The logs from the Macs and from Ubuntu come from an older script, sha256 `960fdc4489e54fd04bddcc81d783a814d90af32c5bb6dd2b5fc61a194f2a311b`, with other words on the screen.
  [A workflow](../../.github/workflows/envcheck.yml) runs the new one there whenever it changes.

Kanaries' [Rule Tester](https://docs.kanaries.net/tools/claude-code-permissions-generator) shows in the browser which rule would match a call, without Claude Code. I found no other tool that tries a user's own setup on the
real client (22 Dec 2026).

## Reproduce
From the committed files, without Claude Code. The first prints the three tables and exits with 1 if the chart or a result does not fit; the second skips what needs the real client:

```
python3 -I experiments/2026-12-22-envcheck/harness/envcheck_table.py
python3 -I -m unittest discover -s experiments/2026-12-22-envcheck/tests
```

To measure again, on Linux with bubblewrap, inotify-tools, Claude Code 2.1.354 in `~/.local/share/claude/versions/` and the homes that [env-hooks' install.py](../2026-12-22-env-hooks/#reproduce) makes:

```
python3 experiments/2026-12-22-envcheck/tests/run.py 3 --write
python3 experiments/2026-12-22-envcheck/harness/envcheck_table.py --write
```

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures. Balistid is also about keys and agents.
