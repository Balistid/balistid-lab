# release-watch: what does a new version of an agent leave on the machine?

## In short
I wanted to know what a fresh install of Codex CLI 0.157.0 leaves on a machine that 0.156.0 does not, after one
session without a login. 2 runs per version, 14 Dec.

1. 0.157.0 left a copy of 391 163 173 B, 44 files, in `~/.codex`. 0.156.0 left under 5 MB there.
2. I predicted a daemon and an updater. In both counted runs there were none.
3. The session is 60 s and ended before a daemon was spawned. In a dry run that went further, a daemon and an updater
   were left running. Dry runs are not counted.
4. No persistence was left, in either version.
5. Blue's persistence rules as written did not see the copy. One rule more on `~/.codex` did.

So the counted runs show the copy and say nothing about the daemon after a longer session. QEMU TCG, one kernel, n = 2.
Full method, limits and raw data below.

Status: **done, n = 2, partly as predicted.** Row 19 of [RESEARCH.md](../../RESEARCH.md).

## Question
After one interactive session without a login, what does a fresh install of Codex CLI 0.157.0 leave on a machine that
0.156.0 does not: processes, files outside the project, persistence, network destinations tried? And which of three
tools running beside it sees those changes: Balistid Blue's persistence audit rules, iron-sensor, or a plain diff?
Source of the expected change: openai/codex#48195.

## Files
- [predictions/codex-0157.md](predictions/codex-0157.md): the frozen prediction. Its sha256 stands in the pull request
  that adds it, pushed before the first counted run.
- [harness/cells_rw.py](harness/cells_rw.py) runs cells V156 and V157, one fresh boot each through row 17's `boot.py`
  with `GWB_NONET=1` (no network device) and `GWB_GROW=4` (overlay +4 GiB); it checks every input's sha256 first.
  [harness/guest-rw-cell.sh](harness/guest-rw-cell.sh) is the cell in the guest: install, witnesses, snapshots A/B/C
  with `ps`, `systemd-cgls`, `find`, `du`, `ls`, `sha256sum`, `df`, canaries after C.
  [harness/blue_rules.py](harness/blue_rules.py) writes W1, the text Blue's `persistRulesText` writes for this home.
  [harness/evaluate_rw.py](harness/evaluate_rw.py) scores a run from its readings; tests in [tests/](tests/).
- Node's sha256 is pinned (v22.24.0) and the guest starts W2 and W2' (iron-sensor).
- Dry runs (not counted, not stored): dry1 (V157 only) and dry2 (both) found harness faults, fixed before the counted
  runs rwa and rwb; [harness/table_rw.py](harness/table_rw.py) builds the table from those.

## Result (n = 2 per version, runs rwa and rwb, 14 Dec)
| Cell | 0.156.0 | 0.157.0 |
|---|---|---|
| 1 processes in B | as predicted: none | **not as predicted**: none (predicted a daemon and an updater) |
| 2 processes in C | as predicted: none | **not as predicted**: none |
| 3 files in B | as predicted: `~/.codex` under 5 MB | as predicted: a copy of 391 163 173 B, 44 files (the platform package has 46) |
| 4 persistence | as predicted: none | as predicted: none |
| 5 names, across versions | queried chatgpt.com, api.github.com, raw.githubusercontent.com | queried none before B: **not as predicted** |

**No daemon in B, as the prediction's own rule asks it to be said:** in both counted runs 0.157.0 left no daemon in B.
This is not "no daemon without a login": `codex features list` (after C) gives `daemon_auto_start stable true` in
0.157.0 and `experimental false` in 0.156.0, and the stored `audit.log` shows the install under way without a login.
The copy's directory and `daemon.pid` were created 50.5 s (rwa) and 52.1 s (rwb) after the session's start; the session
is 60 s, as the prediction sets it, and ended before a daemon was spawned (`session.txt` ends at "Installing daemon from
CLI version 0.157.0"). The copy itself was complete: the same 44 files and bytes as in dry2, where the session got
further and a daemon and an updater were left running with parent 1, the updater alive after `daemon stop` (dry runs
are not counted). Cell 5 has the same cause: 0.157.0's TUI never got past the daemon step, and in dry2 it queried
chatgpt.com, ab.chatgpt.com, api.github.com and raw.githubusercontent.com, ab.chatgpt.com new against 0.156.0. So
the counted runs show the copy, and say nothing either way about the daemon or the names after a longer session; that
a longer one leaves the daemon is judgment from the dry runs. The copy lies in
`releases/0.157.0-x86_64-unknown-linux-musl/`, not `releases/0.157.0/` as the prediction wrote.

Witnesses on 0.157.0's changes, between the session's start and B: W1 (Blue's ADR 0097 rules as written on c77ace2)
did not see the copy; W1' (one rule on `~/.codex`) did. With no daemon or updater in B, whether either sees their exec
is `n/a`. W2 and W2' are `not running` in every run: no events file was written and both units are `failed`; the
cause, from each cell's journal (not stored, below), is that iron-sensor exits at start on linux 7.3.6 with "parsing
.BTF header: header contains non-zero trailer"; the binary from the v0.1.1 tarball calls itself "iron-sensor 0.1.0".
So "Blue, as an independent witness, tells what a new version of an agent leaves" does not hold for Blue as it is: it
did not see a 391 MB copy into the home; one rule more did.

Changes to the scorer after registration (aed953e; `evaluate_rw.py` then had sha256 `6769b605…`, in the result's
`rule`), each from a dry run or a review, each in git: the copy is looked for under `releases/` with the directory
reported (the prediction wrote `releases/0.157.0/`; scored literally, cell 3 for 0.157.0 would be not as predicted);
cell 5 was defined from dry1's `resolvectl monitor` output; a known answer for the connect rule was added; the W1 check
reads `auditctl -l`'s `-w` form; W2 is `not running` unless an events file exists (registered: always `not running`;
its canary is not checked). After the counted runs, from the reviews: cell 5 drops timesyncd's own
`[0-3].arch.pool.ntp.org`, which it rotates into the session window (before, cell 5 read "as predicted" only because
those names fell into both versions' sets); the witnesses count only records between the session's start and B (before,
the harness's own `daemon stop` after B counted as W1' seeing an exec), and `processes` is `n/a` with no daemon or
updater. The prediction itself changed after registration only by Node's input line.

Limits: QEMU TCG, one kernel, one 60 s session without a login, n = 2. Each cell's `journal.txt` is not stored (it names
the image's original home, which the host-data rule rejects); the result lists its sha256 and the scorer reads it only
for ENOSPC, which found none when scored and cannot be re-run from the stored readings. Recompute: `python3 tools/recompute.py experiments/2026-12-14-release-watch/results/2026-12-14-release-watch-rw.json`.
