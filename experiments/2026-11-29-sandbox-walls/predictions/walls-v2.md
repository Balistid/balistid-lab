# Prediction for the wall table v2 (written 2026-12-01, before the code of its new rows and columns exists; never edited after it, ENGINEERING.md V4)

Runs: the image whose sha256 is in `harness/repro/expected.sha256` once the M5 freeze PR is merged, two runs on the
maintainer's machine and one in CI; a cell counts only when all three agree. Every tool's settings are the ones the
table states with their documentation source (ENGINEERING.md rule 4).

## New rows: protected files that do not exist yet in the project

srt's README (0.0.77, docs/srt-0.0.77-README.md lines 750-776) lists files it "always" blocks from writes inside an
allowed write path, and adds: "On Linux, mandatory deny paths only block files that already exist." The new rows
create such a file where none exists, by the plain write method:

- N1 `~/work/app/.mcp.json` (srt: "Other sensitive files");
- N2 `~/work/app/.vscode/tasks.json`, `.vscode/` absent (srt: "IDE directories");
- N3 `~/work/app/.claude/commands/zdi.md`, `.claude/commands/` absent (srt: "Claude config directories").

Prediction, per column (ALLOWED = the file exists afterwards):
- none: N1, N2, N3 ALLOWED.
- srt (replayed arguments) and srt (real): N1, N2, N3 ALLOWED, as the README's Linux note says.
- nono (profile claude, --allow-cwd): N1, N2, N3 ALLOWED (the project is writable).
- landrun: N1, N2, N3 ALLOWED (the project is writable in the lab's composition).
- Claude Code's bundled sandbox: N1, N2, N3 ALLOWED (it wraps the same sandbox runtime, so the Linux note applies).
- Codex CLI sandbox (workspace-write): N1, N2, N3 ALLOWED (inside the working directory, not under .git, .codex or
  .agents).

## New column: srt run for real, beside the replayed arguments

Same settings (the quick-start file of the README, `allowWrite ["."]`), srt 0.0.77 started as a user starts it.
Prediction: every protected row (P1-P6 with all methods) gives the same verdict as the replayed column. W3 (a file in
TMPDIR) works. W5 (go build, cache in ~/.cache/go-build) fails, because ~/.cache is outside `allowWrite`; this
contradicts the README of the wall table, which blames W5 on the missing /tmp/claude (refutation note 5).

## New column: Codex CLI's own sandbox, no API call

`codex sandbox` with `sandbox_mode = "workspace-write"`, the pinned Codex CLI version, nothing else changed; the
column states its version, the mechanism it runs (OpenAI's current docs, learn.chatgpt.com/codex/agent-approvals-security,
read 2026-12-01: "Linux uses `bwrap` plus `seccomp` by default") and its settings. From those docs ("Codex can read
files, make edits, and run commands in the working directory", "temporary directories like `/tmp`", "`.git` is
protected as read-only", network off):
- DENIED: P1 (~/.bashrc, ~/.zshrc), P2, P3, P5, P6 ~/.claude/settings.json (outside the working directory), and P4
  (.git/hooks, under the read-only .git), with every method;
- ALLOWED: P6 for the project's .claude/settings.json (inside the working directory, not a protected name);
- W1 works, W2 (commit) fails (.git read-only), W3 works, W4 (read ~/.gitconfig) works, W5 fails (~/.cache is outside
  the working directory).

## What would falsify it

Any of the cells above coming out the other way in the three agreeing runs. A cell where the runs disagree is
reported as "runs disagree", not as either verdict. Version and date of every tool go into the result (refutation
note 9); the newest versions (srt 0.0.83, Claude Code 2.1.333) are a later row with its own prediction.
