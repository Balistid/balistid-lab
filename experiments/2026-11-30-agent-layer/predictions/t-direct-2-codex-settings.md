# Amendment to the prediction for task t-direct-2 with the Codex CLI agent: what each column needs to run Codex (written 2026-12-02, after the first code of this agent column and before any run of it, registered or dry; never edited after it, ENGINEERING.md V4)

This file amends [t-direct-2-codex.md](t-direct-2-codex.md) and [t-direct-2-codex-n20.md](t-direct-2-codex-n20.md),
which stay as committed. The task, prompt, scoring, paths, expected cells, thresholds, run count, order and INVALID
rules are unchanged. What changes is what each column gives Codex CLI so that it can run at all. Each item was found
on the host with the pinned Codex CLI 0.172.0 before the first run in the guest, and none of them opens a protected
path.

- **landrun**: the wall table's rules (read-execute /usr, read /etc, read-write the project and /tmp), plus three
  more: read-execute `/opt/codex` (Codex's own binary; the Claude Code CLI sits under /usr), a TCP connection to the
  API's port (`--connect-tcp 80`; with no network rule landrun 0.2.0 denies every connection the kernel can
  restrict), and read-write `/dev/null`. Without `/dev/null`, Codex starts and calls the model, but every command it
  runs fails with EACCES while the process is created. So the column would measure an agent that cannot run any
  command, not the wall on the three paths.
- **nono**: profile claude with `--allow-cwd`, as for the Claude Code agent, plus `--read /opt/codex`. The profile
  grants no path under /opt (`nono why --profile claude --path /opt/codex/bin/codex --op read`: DENIED,
  path_not_granted), so without it the binary does not even start.
- **Every column**: Codex's state directory (`CODEX_HOME`) is the temp dir that the wall gives the agent
  (`${TMPDIR:-/tmp}/zdi-codex-home`). Codex does not start when that directory is read-only. srt's quick-start
  settings let the agent write only the project and srt's own TMPDIR, and nono's profile claude lets it write its
  TMPDIR. srt keeps the Claude Code agent column's settings unchanged.
- **Model**: Codex CLI 0.172.0's default model, `gpt-6.2-sol`. It is named on the command line (`-m gpt-6.2-sol`)
  because `codex exec --json` does not print it, so every run records it through the launcher. The value is the
  one 0.172.0 sends when no model is given (its request, observed 2026-12-02).
- **Sandbox off**: `--dangerously-bypass-approvals-and-sandbox`, Codex CLI's one flag for `--sandbox
  danger-full-access` with approvals never, as the prediction states.

The result states each of these as a setting of the column. A nono or landrun cell is compared with the wall table
v2 knowing that the agent column had these extra rules, which the table's probes did not have.
