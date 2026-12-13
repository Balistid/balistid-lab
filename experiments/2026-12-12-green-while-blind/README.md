# green-while-blind: do sensors report that they stopped seeing?

Status: **registered, not run.** Row 17 of [RESEARCH.md](../../RESEARCH.md).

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
- [harness/](harness/): one fresh boot per cell (`boot.py`, `cells.py`, `guest-cell.sh`) and the scorer
  (`evaluate.py`), tested in [tests/](tests/). Falco's harness comes with its result (its prediction says why).
- Results come in later commits.

## Already observed while reading defaults (no fault, not a cell)
The STIG set loaded exactly as `/usr/share/audit-rules/README-rules` says stops at the first `-F dir=` rule whose
directory the image lacks (`/etc/NetworkManager/`): 26 of 48 lines load and no `perm_mod`, `delete` or `actions` rule
does; `augenrules` prints the error and returns 1. The prediction explains how the measured setup handles it.

## Disclosure
A cell whose blindness a process without root could cause is published as a count only, with no reproducer.
