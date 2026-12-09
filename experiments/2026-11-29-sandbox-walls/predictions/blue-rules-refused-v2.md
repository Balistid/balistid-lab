# Balistid Blue's audit rules and a refused write or chmod, v2: the write through cp (written 2026-12-09)

A new task after v1 stopped ([blue-rules-refused.md](blue-rules-refused.md), stop (a)); v1 is not edited. Exploratory
in the same sense: a copy of image v4 whose init is replaced through `debugfs`, not the verified image.

## Why v2

v1's write was `/usr/bin/python3`, which image v4 does not contain (`debugfs` on the image: not found); the tools had
been checked on the build host, not in the image. Its one booted run, b142, wrote nothing (the writes exited 127,
landrun's two exited 1) and missed the control write known answers, so it stopped on (a) and reports nothing about the
layers. b142's log also holds the chmod attempts of every case; v1's stop rule bars reporting them, but they were
observed once, before this file was written, so v2's chmod cells are not blind (this file copies v1's prediction
unchanged). An earlier attempt, b141,
did not boot at all. Before this file, one dry run (b14dry, `harness/blue_rules_dry.sh`, data in
`results/2026-12-09-blue-rules-dry/`) called every tool v2 uses once, with no refused attempt and no Balistid Blue rule,
so it observed nothing about the layers: cp, chmod, setpriv and landrun exit 0, `path=` and `dir=` rules can be added,
and cp opens an existing target with `O_WRONLY|O_TRUNC` and no `O_CREAT` (its openat record). The dry run saw that
open only when it succeeded, as root; whether a refused cp reaches the target's open, and with which flags, it did not
exercise: a refused cp whose open is not recorded falls under stop (b), one with other flags under the method check.

## What changes from v1

Only the write: `cp <source> f`, where f exists and the source is a file in the case's directory outside both rule
directories (readable in every case, Landlock's included). Everything else is v1's: the question, the prior-art
reading, the four cases, the two rule forms in Blue's text each on its own directory, the diagnostic failure rule
added last, the chmod, the 16 cells, the prediction and the known answers.

Method check, added: every write's openat of its target must carry `O_TRUNC` and not `O_CREAT` in its SYSCALL record;
if one does not, the write was not the attempt this file measures, and that counts as a missed known answer.

## Prediction (from v1's source reading)

Every one of the 16 cells carries its rule form's key, with a PATH record of the file (the re-count's `key` and
`file`; a cell counts when the three runs agree on both and on the exit status). In the landlock case the chmod
succeeds (not refused); every other attempt outside control is refused.

## Known answers

The 4 control cells and the 2 landlock chmod cells carry the key, and the method check above holds. If one does not,
the method is broken: stop.

## Kernel

The VM boots the Arch archive snapshot's kernel, linux 7.3.6-arch1-1, sha256
a9276f97f7c61c575953f325d8beb7fdecbf04d88eda78fe527bab6ba40a112a (run_vm.sh checks it), passed through `KERNEL`; not
the host's own kernel (7.3.7 on the run's host).

## Runs

Three counted runs on the kernel above; a cell counts only if all three agree. No replacement run: the run budget set
for row 14 before v2 is six runs, and b141, b142 and b14dry used three, so a technical failure of any v2 run ends v2
as stopped (c); the re-count stops on (c) unless it has exactly three valid runs on that kernel. No run is repeated
after a stop.

## Stop

Nothing about the layers is reported, only the stop and its reason, if:
- (a) a known answer above is missed;
- (b) an attempt predicted refused is not refused (the setup did not refuse);
- (c) a run fails technically, the work runs past twice its estimate (about 6 hours), or needs a new image build or
  root on the host.

## What it cannot show

As v1: one kernel, tmpfs only, no AppArmor, two attempts; whether Blue's two rule forms carry an event for a refused
write or chmod on this kernel, not why. Nothing about unlink, rename or create, nor about Blue's other rules.
