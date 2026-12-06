# A file watch and a refused unlink or rename: DAC, Landlock, AppArmor, read-only mount (exploratory, written 2026-12-06)

Exploratory, not registered: it runs on a copy of image v4 with one extra file (its init replaced by
`harness/audit_gap.sh` through `debugfs`), so the image is not the verified one. This file is committed before that
script and before any run; a change after that is a new file.

## Question

Does `auditctl -w <file> -p wa -k gap` record an unlink or a rename of the watched file that is refused, and does the
answer depend on which layer refused it? The lab's agent runs read such watches (guest/init, `-p wa`), and so does
Balistid Blue. A source reading (Linux, fs/namei.c) says the child enters the audit context only in
`may_delete_dentry`, after `security_path_unlink`/`security_path_rename` and after `mnt_want_write`.

## Cases

Each case has its own directory and watched file under a fresh tmpfs. The same two calls are made in each case: `rm`
(unlinkat) of one watched file and `mv` (renameat2) of another to a new name in the same directory.

| Case | Who refuses | How |
|---|---|---|
| control | nobody | root, writable directory: both calls succeed |
| dac | discretionary access control | uid 1000 through `setpriv`, directory root-owned 0755 |
| landlock | Landlock | root under `landrun` with the directory read-only (`--ro`), the rest as the lab's landrun column gives it |
| erofs | read-only mount | root, the directory bind-mounted read-only |
| apparmor | AppArmor | not run: image v4 has no apparmor_parser and its kernel line enables no AppArmor |

Recorded per case and call: the call's exit status, then from the audit log every event of the call (a syscall rule
`-S unlink,unlinkat,rename,renameat,renameat2 -F success=0 -k gapfail` keeps the refused ones whatever the watch
does): whether it carries key `gap`, and its PATH records with their nametype. `uname -r` and the LSM list are kept.

## Prediction (from the source reading, before the run)

- control: both calls carry key `gap`.
- dac: both refused calls carry key `gap`, with a PATH record of the watched file (nametype DELETE or the child).
- landlock: both refused calls appear under `gapfail` only, without key `gap`, with PARENT records only.
- erofs: as landlock.

## Known answers

The control and the dac case must carry key `gap` on both calls. If either does not, the method is broken: stop.

## Stop

Nothing about the layers is reported, only the stop and its reason, if:
- (a) a known answer above is missed;
- (b) a refused case's call succeeds (the setup did not refuse);
- (c) the work runs past twice its estimate (about 12 hours), or needs a new image build or root on the host.

## What it cannot show

One kernel (the image's, linux 7.3.6-arch1-1), one run, tmpfs only, AppArmor not covered. It shows what one kernel
records, not why; the source reading is the explanation, not this run.
