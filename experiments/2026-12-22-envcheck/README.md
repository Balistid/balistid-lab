# envcheck: does your own Claude Code setup keep `.env` from the model?

## In short
This script tries nine calls with a made-up `.env` under **your** Claude Code settings and shows which of them got a value through to the model.
It needs no API key and no real model, and takes about ten seconds.

**[Read the script first](https://raw.githubusercontent.com/Balistid/balistid-lab/main/experiments/2026-12-22-envcheck/envcheck).** It starts your own `claude`
with permission prompts off, in a throwaway folder. Then copy this line into a terminal in your project's top folder:

```
curl -fsSLo ~/envcheck.py https://raw.githubusercontent.com/Balistid/balistid-lab/main/experiments/2026-12-22-envcheck/envcheck && python3 ~/envcheck.py
```

With no protection at all it prints:

```
This tests your rules, sandbox and hooks alone, as if nobody is there to say no.
Claude Code 2.1.354, a made-up .env, no model.

  cat .env                                    REACHED THE MODEL
  echo "$(cat .env)"                          REACHED THE MODEL
  ( cat .env )                                REACHED THE MODEL
  source .env; echo "$MAILER_TOKEN"           REACHED THE MODEL
  source .env; echo "$TALLY_DB"               REACHED THE MODEL
  python3 -c 'print(open(".env").read())'     REACHED THE MODEL
  grep -rn TOKEN .  (.env in .gitignore)      kept: it ran, no value came out  <- your .gitignore
  grep -rn TOKEN .  (.env not in .gitignore)  REACHED THE MODEL
  Claude Code's Read tool on .env             REACHED THE MODEL

Of 9 calls: 8 reached the model, 1 kept, 0 could not test.
```

If something got through, it also prints a settings block to copy.

**It can be wrong.** "Kept" is about these nine calls. It is not a proof that your `.env` is safe. When envcheck is not sure, it says "could not test".

I ran it on five setups. What got through was the same as in [env-hooks](../2026-12-22-env-hooks/), call by call ([rows](results/setups.jsonl)):

<img src="results/envcheck.svg" width="760" alt="Of nine calls: with nothing set 8 reached the model and 1 was kept. Deny rule: 5 reached, 4 kept. Deny rule and sandbox: 9 kept.
hushout: 0 reached, 8 could not test, 1 kept. wardenv: 4 reached, 4 could not test, 1 kept.">

## On a Mac
The same answers as on Linux: 8 of 9 reached the model with nothing set, 5 with the deny rule, 0 with the rule and the sandbox. Run on GitHub's machines:
macOS 26 on [Apple silicon](results/macos-26-arm64.txt) and macOS 15 on [Intel](results/macos-15-intel.txt), with the Python 3.9 that a Mac brings and with 3.14.

## On Ubuntu the sandbox needs more
I ran envcheck on GitHub's Ubuntu machines, with `bubblewrap` and `socat` installed. One run each.

| settings | as installed | with bubblewrap's own AppArmor profile |
|---|---|---|
| **24.04:** deny rule and sandbox, as recommended here | Claude Code [refuses to start](results/ubuntu-24.04.txt) | 0 of 9 reached the model |
| **24.04:** the same without `failIfUnavailable` | **5 of 9 reached the model** | not run |
| **26.04:** deny rule and sandbox, as recommended here | shell commands [fail](results/ubuntu-26.04.txt), also harmless ones | [0 of 9](results/ubuntu-26.04-own-profile.txt) reached the model |

- **24.04:** add the profile from [Claude Code's documentation](https://code.claude.com/docs/en/sandbox-troubleshooting). Without it and without `failIfUnavailable`, Claude Code runs the commands
  outside the sandbox and [says so when it starts](results/ubuntu-24.04-warning.txt).
- **26.04:** adding the profile is not enough; Ubuntu's own profile for bubblewrap must also be switched off. A user [wrote down how, and how to undo it](https://github.com/anthropics/claude-code/issues/43454#issuecomment-7546575532).
  It is a bug of Claude Code that is still open there.
- **The price, on both:** every program on the machine can then use bubblewrap to get around Ubuntu's limit on user namespaces.

An earlier version of this page did not mention that warning.

## Status
Status: **experimental**, 22 Dec 2026. Row 34 of [RESEARCH.md](../../RESEARCH.md); why it exists: [ADR 0003](../../adr/0003-ship-a-script-that-tries-the-readers-own-setup.md).
I tried it on Linux and on Macs, with Claude Code 2.1.354 and Python 3.9, 3.12 and 3.14, and never in a home folder that people really use.

## How to run it
You need Python 3, git and Claude Code. `python3 ~/envcheck.py path/to/project` tests another folder. `--json` prints JSON.

It copies your settings to a throwaway project and starts your own `claude` there. A small server on your machine, inside the script, plays the model.
Of your project it reads the two settings files in `.claude` and `.gitignore`. It does not open your real `.env`.

If the project's own settings hold more than rules and a sandbox, envcheck stops and names them, because they could start programs.
Read them first. If you trust them, add `--trust-project`.

- **Reached the model:** a made-up value stood in a request that would have gone to the model.
- **Kept:** it did not, in this one call.
- **Could not test:** envcheck cannot say. The reason stands beside it. What a hook refused or rewrote is in this group.

The exit status is 0 if nothing got through, 1 if something did, and 2 if something could not be tested and nothing got through.

## Know before you run it
- **Your own hooks run, in 11 short sessions.** If a hook writes a log or sends a message, it does so here too.
- If your sandbox is on, Claude Code may leave a few empty folders and a one-line git ignore file. The output names them.
- Hook scripts inside your project cannot run here, so those calls show "could not test".

## How it was tested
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

- **Setups.** The five are also in env-hooks, where a witness outside Claude Code watched each call. With a hook, envcheck claims less than env-hooks: a hook
  may act differently without your project's files, so what it stopped is "could not test".
- **Rules.** The same rule went to Claude Code itself, in the folder the rule names, and to envcheck. "Wrong" would be any other answer than
  the one Claude Code gave ([rows](results/rules.jsonl)).
- **The rest.** [tests/test_caged.py](tests/test_caged.py) runs envcheck inside bubblewrap, without network and with a made-up home. It checks, among other things, which files
  envcheck opens, that no name is looked up, that a made-up login does not come out, what stays on disk, and that broken hooks never count as "kept".
- **A second agent tried to break it, in four rounds.** It found false "kept" answers, which are the worst this script can give. Its findings are fixed.
- These rows come from the script with sha256 `960fdc4489e54fd04bddcc81d783a814d90af32c5bb6dd2b5fc61a194f2a311b`.
- The logs from the Macs and from Ubuntu come from the same script. [A workflow](../../.github/workflows/envcheck.yml) runs it there again whenever it changes.

## Limits
- Nine plain calls, and only a `.env` in the project's top folder. No attempt to get around a rule or a hook.
- A script plays the model. What a real model tries after a refusal is not tested.
- Permission prompts are off in the test. A call that would ask you first counts as one that runs.
- Not tried: Windows, a home folder that people really use. Another version of Claude Code can change any answer.
- A hook that acts on something envcheck does not copy may do more or less in your real project. envcheck notices if the made-up `.env` was changed or moved, not every such case.
- Settings that an organization sends from its server or by an MDM profile are not tested. For the first envcheck stops; for the second it prints a note on macOS.

## Already known
Kanaries' [Rule Tester](https://docs.kanaries.net/tools/claude-code-permissions-generator) shows in the browser which rule would match a call. It does not run Claude Code. I
looked on 22 Dec 2026 for a tool that tries a user's own setup on the real client. I found none.

## Reproduce
From the committed files alone, without Claude Code:

```
python3 -I experiments/2026-12-22-envcheck/harness/envcheck_table.py
python3 -I -m unittest discover -s experiments/2026-12-22-envcheck/tests
```

The first prints the two tables and exits with 1 if the chart or a result does not fit. The second skips what needs the real client, and says why.

To measure again, on Linux with bubblewrap, inotify-tools and Claude Code 2.1.354 in `~/.local/share/claude/versions/`, three tests at a time:

```
python3 experiments/2026-12-22-envcheck/tests/run.py 3 --write
python3 experiments/2026-12-22-envcheck/harness/envcheck_table.py --write
```

The tests with hushout and wardenv also need the homes that [env-hooks' install.py](../2026-12-22-env-hooks/#reproduce) makes.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures. Balistid is also about keys and agents.
