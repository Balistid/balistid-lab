# release-watch: what does a new version of an agent leave on the machine?

Status: **registered, not run.** Row 19 of [RESEARCH.md](../../RESEARCH.md).

## Question
After one interactive session without a login, what does a fresh install of Codex CLI 0.157.0 leave on a machine that
0.156.0 does not: processes, files outside the project, persistence, network destinations tried? And which of three
tools running beside it sees those changes: Balistid Blue's persistence audit rules, iron-sensor, or a plain diff?
Source of the expected change: openai/codex#48195.

## Files
- [predictions/codex-0157.md](predictions/codex-0157.md): the frozen prediction. Its sha256 stands in the pull request
  that adds it, pushed before the first counted run.
- The harness reuses row 17's `boot.py` (one fresh boot per cell, QEMU TCG); it comes in a later commit, before the
  first counted run.
