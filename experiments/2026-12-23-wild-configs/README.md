# wild-configs: one line closes `.env`, another lets Python read it in Manual mode

## In short
**1,225 of 15,129 public Claude Code settings files with a rule that names a `.env` file (8.1 %) also let Python, Node, Bash or every shell command run unasked in Manual mode, sandbox off.**
691 have hooks or plugins that may protect it.

This counts files, copies too, not people. **A terminal session usually starts in auto mode, which drops such broad rules** ([documentation](https://code.claude.com/docs/en/permission-modes)); another model decides, untested here. `claude -p` and the Agent SDK start in Manual mode, where these rules count.
86 start in Manual mode or `dontAsk`, 187 in `acceptEdits`, untested.

On Claude Code 2.1.354, in Manual mode, such a rule beside `Read(./.env)` let the program print a made-up `.env` in 27 of 27 runs ([runs](results/mechanism.jsonl)). Without it, Claude Code always asked.
**This is documented, not a hole** ([permissions](https://code.claude.com/docs/en/permissions)).

<img src="results/wild.svg" width="760" alt="Of 15,129 files with a rule that names a .env file, 1,225 also let a program that can read it run without asking in Manual mode, sandbox off. 494 turn the sandbox on.">

I ran 291 random files without hooks or plugins, unchanged, in Manual mode or the mode they name. **`grep -rn TOKEN .` printed `.env` unasked in 287 if `.gitignore` did not list it, in 0 if it did.**

**With the sandbox on, 140 of 145 fully tested files stopped all nine reads, prompts off.** Without hooks or plugins: 61 of 63, against 0 of 288 random files, sandbox off. Different files, and nine reads are no guarantee.
233 more let nothing through, with up to six calls untested: Claude Code may rerun them outside the sandbox unasked, unless `allowUnsandboxedCommands` is `false`.

**What to do:** keep the rule, list `.env` in `.gitignore`, turn the sandbox on ([settings](../2026-12-22-env-guards/)), [test your own](https://github.com/Balistid/envcheck).

## What got through
| settings | repositories | what got through |
|---|---|---|
| mine: Python allowed beside `Read(.env)`, `Read(**/.env)` or `Read(.env*)`, in Manual mode | none | `.env` printed in 9 of 9 runs |
| random sample without hooks or plugins, each file as it is, in Manual mode or the mode it names | 300, fully tested 291 | `grep -rn` in 287 with `.env` not in `.gitignore`, in 0 with it; any other read in 20, Python in 13. These files were run; the 8.1 % above counts rules in all files |
| the same sample, prompts off | 300, fully tested 288 (none with the sandbox on) | median 5 of nine; nothing in 0, or in 12 if untested counts as closed |
| all with the sandbox on, prompts off | 494, fully tested 145 | nothing in 140, something in 5 |
| of these, without hooks or plugins, like the sample | 193, fully tested 63 | nothing in 61, something in 2 |
| sandbox on, tested in part: Claude Code may leave the sandbox | 233 | nothing in the calls that could be tested |
| all with the sandbox on that let something through | 7 | in 6, no Read rule covers the `.env` I tried; in 1, another cause; in all 7 even the Read tool got it |
| sandbox on, not tested | 114 | 83 forbid the mode without prompts, 17 hold a wildcard that may not work in the sandbox, 14 closed a harmless file too |

## What I counted
On 23 Dec 2026 I searched GitHub for public `.claude/settings.json` files that mention `.env`, without forks.

| files | number |
|---|---|
| counted | 17,811 |
| with a Read deny rule that names a `.env` file ([most common](results/rules.md)) | 15,129 (13,867 different texts) |
| of these, with hooks or plugins | 8,487 |
| of those, with a plugin that is on, or a hook before Bash or Read | 5,634 |
| let a program read `.env` in Manual mode, sandbox off | 1,225 (1,119 different texts) |
| of these, no mode named | 920 |
| `acceptEdits`, not tested | 187 |
| Manual mode named, or auto mode turned off | 54 |
| `auto`, which has no effect from a project's file | 32 |
| `bypassPermissions`, which starts Manual mode if no other settings name one | 27 |
| `dontAsk`; three such rules worked there too, in 9 of 9 runs | 5 |
| not in the 1,225: a mode in which the allow rule let nothing through in my runs | 10 |

## What I ran
[envcheck](../2026-12-22-envcheck/), on Linux, with a script as the model. I kept only `permissions` and `sandbox`, so strangers' hooks never ran.
Of 13 predictions, 4 were wrong ([all](results/predictions.md)).

## Limits
- GitHub's search is incomplete. User and managed settings are not public.
- A project's allow rules work only in a trusted folder.

## Prior art
[XTrace](https://xtrace.ai/blog/coding-agent-allowlists-deny-rules) counted rules in public settings files and ran none. [ShellSieve](https://arxiv.org/html/2606.15549) tested public command denylists, not on the client.
I looked for a count like this, or public `.env` rules run on the client. I found none.

## Reproduce
```
python3 -I experiments/2026-12-23-wild-configs/harness/publish.py
python3 -I experiments/2026-12-23-wild-configs/tests/run.py

# To measure again, in an empty folder, with the scripts in harness/ (they look for envcheck in
# ~/Projects/balistid-lab-envcheck/experiments/2026-12-22-envcheck/; put harness/envcheck-960fdc44 there, the version that these runs used):
# list.py, fetch.py (into raw/), classify.py, run_wild.py for the three controls and for the sample, run_box.py,
# make_ask.py (into asktool/), run_ask.py mechanism, run_mode.py, run_mode2.py, run_mode3.py, run_ask.py sample, publish.py FOLDER
# The first command recomputes what the rows give. The file counts need the raw files, which stay private.
```

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
