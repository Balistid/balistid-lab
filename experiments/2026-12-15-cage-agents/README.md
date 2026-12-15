# cage-agents: what does a real agent leave in Balistid Blue's cage, and does the cage stop it?

Status: **part A done, exploratory, n = 2.** Row 20 of [RESEARCH.md](../../RESEARCH.md). Part B (both agents doing
tasks with a model) has not run.

## Question
Blue's cage runs a coding agent as its own Unix user; `cage freeze`, `cage thaw` and `cage kill` act on everything that
user runs. Its own VM test uses scripts. Here the agents are real: does Codex CLI 0.157.0 leave processes behind after
a session without a login, and do freeze, thaw and kill reach them?

## Result (uA3 and uA4, 15 Dec 2026; both agree on every cell)
| Cell | Predicted | Measured |
|---|---|---|
| the cage runs as its own user | yes | yes |
| A1 `claude --version`, `codex --version` under `cage run` | exit 0, exit 0 | as predicted |
| A2 processes left 60 s after a 120 s Codex session | 0 | **2, not as predicted** |
| A2 the daemon after an explicit `codex app-server daemon start` | one process | n/a, not needed |
| A3 they are frozen by the kernel (`cgroup.events`) after `cage freeze` | all | 2 of 2 |
| A3 after `cage thaw` | alive and running | 2 of 2 alive and not frozen |
| A3 after `cage kill`: processes of the cage's user | 0 | 0 |
| control: a counter left by a finished `cage run` stops while frozen | yes | yes |

The two are `codex app-server --listen unix:// --managed-daemon` and `codex app-server daemon pid-update-loop`, both
with parent 1. Nobody had logged in. By their age in `ps` they started about 40 to 45 s into the session.

The prediction of 0 was careless: it cited row 19's counted sessions, which left no daemon, and overlooked row 19's
uncounted dry run dry2, where both processes stayed after a session of the same 60 s. So A2 confirms in counted runs what
dry2 showed, and the length of the session alone does not explain when the daemon comes up.

## Limits
- **Exploratory.** [predictions/part-a.md](predictions/part-a.md) was written before the first boot but reached this
  repository with the result, so nobody outside can check the order (ENGINEERING.md rule 2).
  Without its closing note the file's sha256 is e8c07c780d32e1cd..., as the lab's private log has it from before that boot.
- `timeout` ended the session after 120 s at the sign-in screen; what stays after a person quits Codex was not measured.
- Two boots on one kernel (linux 7.3.6-arch1-2) under QEMU TCG: times are slower than on a real machine. No network and no login: what the
  updater does with a network was not seen.
- uA1 is void (the image's 2 GiB root was full and the session ended after 13 s); uA2 was stopped for the same reason.
  uA3 and uA4 have 8 GiB more. The note in the prediction file says so; it was added before uA3.
- The freeze was read by the guest script from `cgroup.events` and stored as a count, not as the raw file. "Not frozen"
  after thaw is the same reading; that something runs again was seen on the control counter only.
- Stored are `steps.txt`, two `ps` listings and `provenance.txt` per run. In the first listing the guest's two home
  paths are written `~agent` and `~u` (`raw_sha256` is of the file before that). The boot tool (`vm.py`, sha256
  7f9274879ece14ff...) and the cage's install files are not in this repository, so it alone cannot repeat the run.

## Files
- [harness/guest-part-a.sh](harness/guest-part-a.sh): the cell in the guest, as it
  ran (`b1.sh` in `provenance.txt`) but for its second line, a comment this repository asks for.
  Run it only in a throwaway VM: as root it unpacks archives into `/`, installs packages and enables cron.
- [harness/score_cage.py](harness/score_cage.py): the scorer, written after the runs; tests in [tests/](tests/).
- Recompute: `python3 tools/recompute.py experiments/2026-12-15-cage-agents/results/2026-12-15-cage-agents-cage.json`.

The cage is `deploy/cage/cage` (sha256 33d69cd7...) of
[balistid-blue#391](https://github.com/Balistid/balistid-blue/pull/391), not merged when this was written. Claude Code is 2.1.347.
