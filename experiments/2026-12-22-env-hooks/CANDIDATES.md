# Candidates

Written 22 Dec 2026, after the searches and before the first run of any of these tools. Changed once, before any tool had seen a call: agent-guard went out
and sensitive-canary came in, because agent-guard's own setup check asked for a downloaded binary.

## The rule

A tool is in when all of this holds:

1. Its code is public and carries a licence file with a licence the OSI approved.
2. Its README names `.env` and says that the tool keeps Claude Code from reading it, or keeps its values from the model.
3. It does that as a Claude Code hook or plugin. Deny rules alone are not enough: they are a reference here.
4. It works offline on Linux, without an account.
5. It needs no downloaded compiled binary (rule 5 of [ENGINEERING.md](../../ENGINEERING.md)). A program the Linux distribution packages is fine.

At most six. First the tools named in the issues [103241](https://github.com/anthropics/claude-code/issues/103241),
[107031](https://github.com/anthropics/claude-code/issues/107031) and [115220](https://github.com/anthropics/claude-code/issues/115220), then two named in
the task before the search (`karanb192/claude-code-hooks`, `NatanaelJose/wardenv`), then by GitHub stars.

## In

Stars on 22 Dec 2026. Versions, commits and sums are in [harness/tools.json](harness/tools.json).

| tool | stars | licence | version | how it got in |
|---|---|---|---|---|
| [Nivethan1/hushout](https://github.com/Nivethan1/hushout) | 1 | MIT | 0.5.2 | named in 103241 and 115220 |
| [karanb192/claude-code-hooks](https://github.com/karanb192/claude-code-hooks), plugin `protect-secrets` | 608 | MIT | 1.4.12 | named in the task |
| [NatanaelJose/wardenv](https://github.com/NatanaelJose/wardenv) | 6 | MIT | 0.3.0 | named in the task |
| [kenryu42/cc-safety-net](https://github.com/kenryu42/cc-safety-net) | 2273 | MIT | 2.10.3 | stars |
| [GetSHIM/shim-cli](https://github.com/GetSHIM/shim-cli) | 42 | Apache-2.0 | 1.2.3 | stars |
| [coo-quack/sensitive-canary](https://github.com/coo-quack/sensitive-canary) | 33 | MIT | 0.17.0 | stars |

## Out

| tool | stars | why |
|---|---|---|
| DotShield (npm `dotshield`), named in 103241 and 107031 | | rule 1: its own licence, a closed binary (stated in the task, not checked again) |
| The `.env` hook by RAKSTU, [printed in an article](https://dev.to/agencykitstudio/what-stops-claude-code-reading-env-read-rules-and-a-363-line-hook-2p77), named in 103241 and 107031 | | rule 1: the article gives no licence |
| Stashbase, named in 107031 | | rule 3: runs Claude Code in a sandbox of its own |
| [PromptAudit-SaaS/mcp](https://github.com/PromptAudit-SaaS/mcp), named in 115220 | | rule 3: an MCP server the model has to choose |
| [getexord/exord](https://github.com/getexord/exord), named in 115220 | | rule 3: a desktop overlay outside Claude Code |
| [Dicklesworthstone/destructive_command_guard](https://github.com/Dicklesworthstone/destructive_command_guard) | 6457 | rule 1: MIT with an added rider; rule 2 |
| [hashgraph-online/hol-guard](https://github.com/hashgraph-online/hol-guard) | 1169 | rule 2: the README does not name `.env`; rule 5: a native runtime |
| [mauhpr/agentlint](https://github.com/mauhpr/agentlint) | 304 | rule 2: names writes to `.env`, not reads |
| [AGGIB/Stroq](https://github.com/AGGIB/Stroq) | 264 | rule 2: stops calls that send a known secret out, not the read |
| [DataFog/datafog-python](https://github.com/DataFog/datafog-python) | 83 | rule 2: personal data; the README does not name `.env` |
| [mintmcp/agent-security](https://github.com/mintmcp/agent-security) | 77 | rule 2: scans for secrets in general; the README does not name `.env` |
| [tonylee2016/guardians_of_the_token](https://github.com/tonylee2016/guardians_of_the_token) | 74 | rule 5: needs onnxruntime, tokenizers and numpy from PyPI; rule 4: fetches models |
| [diana-random1st/secguard](https://github.com/diana-random1st/secguard) | 53 | rule 1: Commons Clause |
| [94soon/agent-guard](https://github.com/94soon/agent-guard) | 51 | rule 5: needs a gitleaks that prints its version number; the one Arch Linux packages does not, and its setup asks to download one |
| [dwarvesf/claude-guardrails](https://github.com/dwarvesf/claude-guardrails) | 52 | rule 3: for `.env` it writes deny rules |
| [datumbrain/claude-code-privacy-guard](https://github.com/datumbrain/claude-code-privacy-guard) | 30 | meets the rule by its README; the six places were taken |
| [bileet/never-secret](https://github.com/bileet/never-secret) | 11 | the same |
| [versa-training/hush](https://github.com/versa-training/hush) | 6 | the same |

Hits with fewer than 30 stars that are not in these tables were not read. Of the hits with more stars, the ones not in these tables were left out by their
own description or because the README does not name `.env` (scanners, collections, workflow kits).

## Searches

GitHub repository search, sorted by stars, 22 Dec 2026, 16:11 to 16:16 UTC, first 12 or 15 hits each: `claude code hooks secrets`, `claude code hook env protect`,
`claude code hook .env`, `claude code hooks security`, `claude-code secret guard plugin`, `claude code redact secrets`, `claude code protect .env files`,
`claude code hooks collection`, `topic:claude-code-hooks`, `claude code sensitive files hook`, `claude code guardrails hooks`, `coding agent .env secrets guard`,
`claude code credentials protect hook`. npm search: `claude code hook .env secrets`.
