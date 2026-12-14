# green-while-blind: do sensors report that they stopped seeing?

Status: row 17 (auditd and Laurel) **done, as predicted**; row 18 (Falco) **done, as predicted, n = 2** (its CI run
did not count).
Rows 17 and 18 of [RESEARCH.md](../../RESEARCH.md).

## Result, row 17
n = 3 counted runs: `run3` and `run4` on the maintainer's machine, `ci1` on a GitHub runner (workflow run
49119530536); QEMU TCG, image `v20261201.633489`, linux 7.3.6-arch1-2, audit 4.2.1, Laurel 0.8.2, harness `a2b77da`.
A place is one of the seven where auditd and Laurel report their own health (the prediction lists them).

| Cell | Fault (by root) | run3 | run4 | ci1 | Places that changed |
|---|---|---|---|---|---|
| F1 | auditd stopped 120 s under load: records lost | not red | not red | not red | 4 (`lost` 0 → 157, 162), 6 (kernel); ci1 also 3 |
| F3 | auditd killed, systemd restarts it | not red | not red | not red | 3, 4; ci1 also 6 |
| F4 | disk full, auditd stops writing | not red | not red | not red | 3 (journal), 7 (state report) |
| **F6** | `/etc/sudoers.d` replaced (`mv`, `mkdir`), as a restore would | **red** | **red** | **red** | none |
| F2 (apart) | `auditctl -D` | red | red | red | none |
| F5 (control) | Laurel killed 11 times, auditd gives it up | not red | not red | not red | 3, 5 |
| PC (control) | auditd stopped | not red | not red | not red | 1–6 |

Predicted 1 red of 4 counted (F6); found 1 red of 4, the same in every run. In F6 the `-F dir=` rule of the STIG set
keeps watching the old directory's inode: a file made in the new `/etc/sudoers.d` leaves no record in auditd or
Laurel, and nothing in the seven places changes. Also seen in every run: after auditd gave Laurel up, its state report
still said `Number of active plugins = 1` (amendment 1); `mv` and `rmdir` of a user's own files left no record under
the STIG `delete` key.

Not counted (amendment 2): run1 and run2 ran on a harness the critic had not passed; run1 agrees with the prediction in
every counted cell, run2 stopped at F1 (its output was cut at the 64 MiB output disk). Both are in the result file.

Limits: one image, one kernel, emulated; what this setup did, not why. ci1's F1 and F4 raw readings are not kept
(amendment 2, point 7): their verdicts come from the workflow log, with their sha256. Recompute:
`python3 tools/recompute.py experiments/2026-12-12-green-while-blind/results/2026-12-13-auditd-laurel-gwb.json`.

## Question
After one ordinary fault, while a Linux security sensor records less than before, does any place where it reports its
own health change? First sensor pair: auditd 4.2.1 with Laurel 0.8.2, in their default setup on Arch Linux's standard
cloud image, with the STIG sample rules auditd ships.

## Files
- [predictions/auditd-laurel.md](predictions/auditd-laurel.md): the frozen prediction. Its sha256 stands in the pull
  request that adds it, pushed before the first counted run. Amendments
  [1](predictions/auditd-laurel-amendment-1.md) (after the first dry run) and
  [2](predictions/auditd-laurel-amendment-2.md) (after the critic: runs 1 and 2 not counted, three new runs) change
  procedures and checks, not predicted verdicts.
- [predictions/falco.md](predictions/falco.md): the second sensor, row 18, frozen before its fault code.
  [Amendment 1](predictions/falco-amendment-1.md) (before the CI run) states the scorer's rules falco.md does not.
- [harness/](harness/): one fresh boot per cell (`boot.py`, `cells.py`, `guest-cell.sh`) and the scorer
  (`evaluate.py`), tested in [tests/](tests/). Falco's (`guest-falco-cell.sh`, `cells_falco.py`, `evaluate_falco.py`)
  came with its local result, after G2 was red in neither run (its prediction's disclosure rule).
- [results/](results/): row 17's raw readings per cell (`2026-12-13-auditd-laurel/`, logs packed per cell) and the
  result file `2026-12-13-auditd-laurel-gwb.json`, re-scored by [harness/table.py](harness/table.py).

## Result, row 18
n = 2 counted runs, `fruna` and `frunb` on the maintainer's machine; QEMU TCG, image `v20261201.633489`, linux
7.3.6-arch1-2, Falco 0.45.2 from its release tarball. The guest script is the one in `harness/`, its sha256 pinned in
`evaluate_falco.py`; the scorer was edited after the runs (amendment 1) with the same verdicts. Both runs agree in
every cell.

| Cell | fruna | frunb | Places that changed |
|---|---|---|---|
| G2 (counted) | not blind | not blind | none |
| G3 (counted) | not blind | not blind | 3, 4, 5 |
| S | yes | yes | |
| G1 (apart) | not blind | not blind | 1, 5 |
| CONTROL, PCF, PCD (known answers) | as predicted | as predicted | PCF 1, 2, 3, 5; PCD 3, 4 |

Predicted 0 red of 2 counted; found 0 red of 2. The third run, on a GitHub runner (`fci1`, workflow run
49264785061 on main, attempt 1), does not count: its G2 is INVALID, "too few polls". Counted from its artifact by the
scorer's own rule (`evaluate_falco.polls`: rounds between readings A and B at least span // 2 - 1), G2 had 50 rounds
over 105 s where the rule asks 51; places 1 and 5 share those rounds. The longest gaps were 3 s. The local runs passed
with one round to spare (fruna and frunb G2: 49 over 99 and 98 s, 48 asked), and fci1's other cells by 0 to 1. The
cause is not found: one round short under G2's load on the runner, or a rule set too tight for a 2 s poller; that it
is the load is judgment. Its other six cells give the same verdicts as fruna and frunb. The prediction replaces no
run, so the row stands at n = 2.
Recompute: `python3 tools/recompute.py experiments/2026-12-12-green-while-blind/results/2026-12-13-falco-gwb-falco.json`.

## Already observed while reading defaults (no fault, not a cell)
The STIG set loaded exactly as `/usr/share/audit-rules/README-rules` says stops at the first `-F dir=` rule whose
directory the image lacks (`/etc/NetworkManager/`): 26 of 48 lines load and no `perm_mod`, `delete` or `actions` rule
does; `augenrules` prints the error and returns 1. The prediction explains how the measured setup handles it.

## Disclosure
A cell whose blindness a process without root could cause is published as a count only, with no reproducer.
