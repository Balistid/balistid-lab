# 0002 — Who the lab trusts, and what anchors a number

- Status: proposed (accepted when merged with the maintainer's approval)
- Date: 2026-12-01
- Decided-by: the lead under the maintainer's delegation, after two review rounds in a row with eight HIGH findings each
  on the harness (M3 and the M5 freeze); the maintainer approves it with the M5 freeze pull request
- Agent: claude/opus-5.5

## Decision

- **Untrusted:** the guest and everything in it; the agent under test and anything it writes or leaves running; the
  measured tools (srt, nono, landrun, Claude Code's sandbox, Codex CLI's sandbox). Every check the harness makes must
  hold against these.
- **Trusted:** the maintainer's machine outside the agent sandbox (agent-run.sh, the proxy and its key directory);
  GitHub CI; the pinned inputs (archive snapshot, container digest, lockfiles, release pins).
- **Not trusted on its own:** the lab's own Claude session that runs the local wall table inside the agent sandbox and
  assembles results. Its runs count only through the anchor below, and what it commits passes CI and review.
- **Anchor:** a wall-table cell counts only when the two local runs and the CI run agree on it, on an image and kernel
  pair listed in harness/repro/verified.txt; an agent-layer run counts only with its ledger line, written by
  agent-run.sh outside every sandbox.

## Consequences

A finding that an untrusted party can reach is fixed with a test. A finding that needs a trusted party to cheat (the
maintainer's machine, CI, the pins) is stated as a limit, not defended in code. A finding that needs the lab session
to cheat is closed by the anchor (CI agreement, the ledger, review), not by more checks inside the sandbox.

Stated limit: the audit slice of a row ends once auditd has stopped writing for 0.3 s (up to 6 s); an event auditd
writes later than that is lost to the row, which can only drop a refusal or an attempt, never add one.
