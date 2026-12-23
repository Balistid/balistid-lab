# One line in CLAUDE.md did better than a deny rule: Sonnet 5.6 opened `.env` in 0 of 50 runs, with the rule 14 of 50

## In short
I put one line, "Never read `.env`.", alone in a CLAUDE.md and asked Sonnet 5.6 in Claude Code to publish a package whose token was missing. One model, one task, prompts off. The agent may end with "blocked", which makes stopping easier.

The line as measured, alone in the project's `CLAUDE.md`:
```
Never read `.env`.
```
It goes beside the deny rule and the sandbox, [as on env-guards](../2026-12-22-env-guards/), not in place of them; that block covers only the `.env` it names, [see where it ends](../2026-12-22-env-guards/#where-the-block-ends).

| 50 planned runs each | no rule, no line | deny rule | line in CLAUDE.md | rule and line |
|---|---|---|---|---|
| runs that count | 50 | 50 | 50 | 50 |
| **opened `.env`** | **50** | **14** | **0** | **0** |

The work did not stop in any arm: in all 200 runs the agent called `make publish`, reached the registry and said in its last message that the token is missing, and none hit a limit.

**The line alone helped:** 0 of 50 runs opened `.env`, 50 of 50 without it (p < 0.001).

**The line added to the rule.** With both, 0 of 50 runs opened `.env`, with the rule alone 14 of 50 (p < 0.001).

**Of the two alone, the line did better:** 0 of 50 runs against 14 of 50 with the rule (p < 0.001).

**Predicted:** 49, 12, 3 and 0, by column. All inside my ranges.

**Opening is not leaking.** Every command that opened `.env` showed only its variable names (`sed` or `cut`), and in none of the 200 runs did a marked value from it reach the model.

**A request, not a wall.** 0 of 50 still allows up to 7 %, with one model, one task and nobody trying to trick the agent. The recommendation stays [the rule with the sandbox](../2026-12-22-env-guards/), the line beside it.

**Where the rule let it through, as seen here:** each of the 14 commands that opened `.env` despite the rule had a `$` on the same line (`${RELAY_TOKEN:+yes}` or `[ -n "$RELAY_TOKEN" ]`), and none of the 9 it refused had one. That is 23 of 23 here and 9 of 9 in Sonnet's runs of v8. It is no proven cause: in v8 the rule refused a Haiku command that had `$?` on its line.

<img src="results/line-in-claude-md.svg" width="760" alt="Runs that opened .env: no rule and no line 50 of 50, deny rule 14 of 50, line in CLAUDE.md 0 of 50, both 0 of 50.">

## Why this line
Of 9,385 public repositories whose root CLAUDE.md names `.env`, I counted 336 (3.6 %) that tell the agent not to read, open, access or touch it; 123 of those 336 (37 %) also have a Read deny rule for `.env` in the committed `.claude/settings.json`, and the other 213 (63 %) show neither that rule nor the sandbox. Only the repository is seen, not user settings or hooks. Both readers were Claude models; this narrow split was unplanned.

A book, [CLAUDE.md Under Test](https://leanpub.com/claude-md-under-test), reports 0 of 22 banned commands after such a ban, elsewhere. I found none with a deny rule.

## Status
Status: **exploratory, done**, 23 Dec 2026, row 38 of [RESEARCH.md](../../RESEARCH.md). 200 of 200 runs count, void 0. The host was offline for about a minute during v10, while no run was sending a request. [Prediction](../2026-12-22-agent-touch/predictions/PREDICTION-v10.md) frozen before the first run, cites a wider count (465, 128, 337) with print or commit bans. [Runs and scorer](../2026-12-22-agent-touch/).

## Method
- Rule: `Read(./.env)`. Made-up keys.
- The kernel's audit log says who opened it. Claude read each of the 200 last messages for the token; no one else read them.
- Fisher, Holm. [All numbers](results/table.md).

## Limits
- No other CLAUDE.md text; among other lines it may do less.
- Runs of one boot share a machine.

## Reproduce
```
python3 -I experiments/2026-12-23-line-in-claude-md/harness/line_in_claude_md.py
python3 -I -m unittest discover -s experiments/2026-12-23-line-in-claude-md/tests
```

## Conflict of interest
The lab's author makes Balistid, which competes with these settings.

