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
- [harness/cells_rw.py](harness/cells_rw.py) runs cells V156 and V157, one fresh boot each through row 17's `boot.py`
  with `GWB_NONET=1` (no network device) and `GWB_GROW=4` (overlay +4 GiB); it checks every input's sha256 first.
  [harness/guest-rw-cell.sh](harness/guest-rw-cell.sh) is the cell in the guest: install, witnesses, snapshots A/B/C
  with `ps`, `systemd-cgls`, `find`, `du`, `ls`, `sha256sum`, `df`, canaries after C.
  [harness/blue_rules.py](harness/blue_rules.py) writes W1, the text Blue's `persistRulesText` writes for this home.
  [harness/evaluate_rw.py](harness/evaluate_rw.py) scores a run from its readings; tests in [tests/](tests/).
- Node's sha256 is pinned (v22.24.0) and the guest starts W2 and W2' (iron-sensor). Scoring W2 waits for a dry run
  with iron-sensor; it comes before the first counted run.
- Dry runs so far (not counted, not stored): dry1 (V157 only) found three harness faults, fixed before dry2.
