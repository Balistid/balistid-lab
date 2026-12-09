# Balistid Blue's audit rules and a refused write or chmod: DAC, Landlock, read-only mount (written 2026-12-09)

Exploratory in the sense of row 12: it runs on a copy of image v4 whose init is replaced through `debugfs`, so the
image is not the verified one. The prediction, known answers and stop rules are fixed here, before the script and
before any run; a change after that is a new file.

## Question

Balistid Blue watches persistence paths in the home with two rule forms (balistid-blue
`internal/install/decoy.go`, ADR 0097): `-a always,exit -F path=<file> -F perm=wa -k <key>` and the same with
`-F dir=<directory>`. Row 13 counted #361's spots through `auditctl -w` watches as a proxy for these rules, with no
positive control. Does an event carry Blue's key when the write or the chmod it watches for is refused, and does that
depend on which layer refused it?

## Prior art (R9), and what is therefore not measured

Read in Linux v7.3 (torvalds/linux at tag v7.3):

- A `path=` rule is a watch on an inode. It is matched only against the names the call collected
  (kernel/auditsc.c:900-910, inode compare :632-636 through kernel/audit_watch.c:128). `perm=w` on `openat` follows
  the open flags, not the outcome (kernel/auditsc.c:185).
- Write to an existing file: `do_open` records the file's name (fs/namei.c:4803) before `may_open` (:4834, DAC and a
  read-only mount) and before `vfs_open` (:4836, where an LSM's file-open hook runs). Prediction: seen.
- chmod: the lookup records the name (fs/namei.c:2849) before `chmod_common` meets `mnt_want_write` (fs/open.c:674),
  `security_path_chmod` (:681) or `notify_change` (:686). Landlock has no chmod right (security/landlock/fs.c has no
  chmod hook). Prediction: seen; under Landlock the chmod is not refused.
- Not measured here, a prediction from the source only: unlink and rename refused by an LSM (Landlock, AppArmor) or a
  read-only mount return before the deleted name is recorded (fs/namei.c:5695 and :5715 come before `vfs_unlink`,
  which records it in `may_delete_dentry` at :3695; for rename :6289 and :6320 come before `vfs_rename`, :6094), so a
  `path=` rule would see none of them, while a DAC refusal is recorded first (:3695 before :3697). Row 12 observed the
  same for `-w` once. A supporting point, not a measured fact of this lab: another measurement on Linux 7.4-rc5 gave
  the same outcome.
- Also not measured, a property of the rule form: a `path=` rule on a name that does not exist yet (create, link,
  mkdir, mknod, symlink) sees no refused attempt, whichever layer refuses it, a DAC refusal included.
- Landlock's own audit records (since Linux 6.15) are not a ready-made replacement here: denials after an
  `execve(2)` are logged only when the sandboxing program sets `LANDLOCK_RESTRICT_SELF_LOG_NEW_EXEC_ON`
  (include/uapi/linux/landlock.h:161, :209).

## Cases

Each case has two directories under a fresh tmpfs, one per rule form, each holding one existing file. The path form's
directory carries only the `path=` rule on its file; the dir form's directory carries only the `dir=` rule. A rule
`-S openat,fchmodat,fchmodat2 -F success=0` with its own key is added after them, only to keep refused calls for the
log (in run gap2 an event carried only the key of the rule added earlier).

| Case | Who refuses | How |
|---|---|---|
| control | nobody | root, writable directory |
| dac | discretionary access control | uid 1000, file and directory root-owned, 0644 and 0755 |
| landlock | Landlock | under `landrun` with the case's directories read-only, as `harness/audit_gap.sh` runs it |
| erofs | read-only mount | root, the case's directories bind-mounted read-only |

Two attempts per case and rule form: a write that opens the existing file with `O_WRONLY|O_TRUNC`, and a chmod of it
to 0666. That is 16 cells (4 cases, 2 rule forms, 2 attempts). Recorded per cell: the exit status, whether an event of
the call carries the rule form's key, and its PATH records with their nametype; `uname -r` and the LSM list are kept.

## Prediction (from the source reading above)

Every one of the 16 cells carries its rule form's key, with a PATH record of the file. In the landlock case the chmod
succeeds (not refused); every other attempt outside control is refused.

## Known answers

The 4 control cells and the 2 landlock chmod cells carry the key. If one does not, the method is broken: stop.

## Runs

Three counted runs; a cell counts only if all three agree. At most one more run, and only to replace a run that
failed technically (no end line, or the export to the output disk failed); the failed run stays listed as invalid.
No run is repeated after a stop.

## Stop

Nothing about the layers is reported, only the stop and its reason, if:
- (a) a known answer above is missed;
- (b) an attempt predicted refused is not refused (the setup did not refuse);
- (c) the work runs past twice its estimate (about 12 hours), or needs a new image build or root on the host.

## What it cannot show

One kernel (image v4, linux 7.3.6-arch1-1), tmpfs only, no AppArmor, two attempts. It says whether Blue's two rule
forms carry an event for a refused write or chmod on this kernel, not why; the source reading is the explanation.
It says nothing about unlink, rename or create, nor about Blue's other rules.
