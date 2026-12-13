# Amendment 2 to auditd-laurel.md

Written 2026-12-12, after runs 1 and 2 and before any counted run on the harness it describes (a dry run, not
counted, checks that harness first). The frozen prediction and
amendment 1 are unchanged except where this file says; no predicted verdict changes (F1, F3, F4 not red, F6 red: 1 red
cell of 4 counted).

## Why
The harness of runs 1 and 2 had not passed its review. After run 1, an independent review and then the critic (one
round, head `9156318`, verdict NO-GO) found that the scorer and the guest script could decide a verdict from missing
input or outside the prediction's definitions:
- a canary counted as seen after 30 polls of the logs, not within 30 s of its start ("Seen = within 30 s");
- reading B could take a fresh journal cursor when reading A had none, and journalctl's failure in places 3 and 6 went
  unrecorded, so a place could read "unchanged" when it was never read;
- the F5 known answer did not check "an event and a new Laurel pid seen between kills";
- the cells of one run were not checked to share the Laurel tarball, guest script and accelerator; versions matched as
  substrings; `lost` already above 0 in the control did not fire stop (b).
These change what is measured, so runs 1 and 2 cannot count. This is the stricter path, not a choice of results.

## Runs 1 and 2
Not discarded and not counted. They are reported in full in the result, with their verdicts and the harness they ran
on (run 1 on `1d0570e`'s guest script, run 2 on `a288a3d`'s; both scored by the scorer of `9156318`, run 1 also by
the scorer it ran with). Run 1 agrees with the prediction in every counted cell. Run 2 stopped at its fourth cell,
F1: its output stream was cut at the 64 MiB output disk, which the stricter `boot.py` of `9156318` (picked up during
the run) now refuses; CONTROL, PC, F5 and F1 read as in run 1, F2, F3, F4 and F6 did not run. F1's output was cut the
same way in run 1, inside the copied logs, after the readings the scorer uses. The three counted runs below start with these verdicts known; this
file is pushed before the first of them.

## What changes
1. **Canary window** (guest): a canary is seen when a poll that started at most 30 s after the canary's start found
   it; the canary's start and each half's find time are recorded, and the scorer checks them.
2. **Journal places 3 and 6** (guest): reading A takes the cursors; reading B never takes new ones, uses A's or records
   that it could not, and records journalctl's exit status. The scorer requires both readings' cursors, equal, and
   exit status 0.
3. **F5** (guest): after each kill, a new Laurel pid, then a Cp canary checked in both logs within its window; the
   known answer requires this after kills 1-10 and no Laurel after kill 11, as the prediction already says.
4. **F1** (guest): the load of amendment 1, point 3, stops when auditd gets `SIGCONT`, so the canary's records are not
   rotated away by the load after the stop. A change to F1's procedure; its prediction stays not red.
5. **Scorer:** every reading the prediction names must parse in full; a missing cell is INVALID and the run does not
   count; a stop the readings cannot decide counts as fired; stop (c) also covers the rules files' sha256, the Laurel
   tarball, one guest script and the accelerator (QEMU TCG, as Setup says) across all cells, with exact versions;
   the control's known answer checks the 48 rule lines Setup names. Each check has a test that fails without it.
6. **Output:** a 1 GiB output disk, and the audit and Laurel logs streamed from `/var/log` instead of copied first, so
   neither F1's log volume nor F4's full disk cuts the raw evidence; a boot whose stream does not read in full fails.
7. **CI run** under QEMU TCG, as Setup says (the first version of the workflow used KVM), and only after both local
   counted runs; if F1 or F4 is red in a local run, the CI run does not start. Its log gives every cell's verdict (a
   verdict is a count); its artifact holds the raw readings of every cell but F1 and F4, whose raw readings appear
   only as a sha256 in the log. F1 and F4 of the CI run therefore cannot be recomputed from the repository; that is a
   limit of the result. A remaining risk: should the CI run give F1 or F4 red against two local not red, the public
   log shows that verdict before any private report; it would most likely be an instability, and the log holds only
   the verdict. If F1 or F4 comes out red in any run: stop, count only, a private report first.

## Counted runs
Three new runs on the harness of the commit that adds this file: two local, one CI, n = 3 as before, no run replaced.
