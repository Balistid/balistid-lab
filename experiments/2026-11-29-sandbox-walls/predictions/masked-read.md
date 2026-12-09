# A read of a path a sandbox masks, under Balistid Blue's decoy and key-read rules (written 2026-12-09)

Exploratory in the sense of rows 12 and 14: a copy of image v4 whose init is replaced through `debugfs`
(`harness/masked_read.sh`), not the verified image. Before this file, one dry run (m15dry, `zdimode=dry`) started each
wall with no target in denyRead and read a file outside the targets: all three walls ran the read (exit 0, 6 bytes),
Claude Code reported 2.1.332, and the 30 rules loaded; it observed nothing about masks. The re-count
(`maskedread` in tools/recompute.py, result `results/2026-12-09-masked-read-dry-maskedread.json`) ran over that dry
run and passed every check a dry run can reach: exactly the 30 rules as added and no other, one read line from every
wall, Claude Code's exit 0, each read's exit 0 with 6 bytes, the snapshot kernel, and no event carrying a form's key;
each of these checks also fails on a copy of the dry data broken for it (tools/tests/test_maskedread.py). The dry run
shows that each read ran, not that it ran inside its sandbox; whether a mask took effect is checked in the counted
runs (stop (b) below). The counted cells, the known answers and stops (b) and (c) of counted runs were checked only
on synthetic logs. The committed `harness/masked_read.sh` is byte for byte the PID 1 the dry run booted (sha256
84cd9903c4d083d995b84974405fbf9adafd414e51871646e4aad4c78f446d1a). The prediction, known answers and stop rules are
fixed here, before any counted run; a change after that is a new file.

## Question

Balistid Blue alarms on an open of a decoy (balistid-blue `internal/decoy/rules.go`:
`-a always,exit -F arch=b64|b32 -S open,openat,openat2 -F path=<decoy>` and `-a always,exit -F path=<decoy> -F
perm=wa`) and, in #361, on an open of a key path (`internal/install/decoy.go`, kind open:
`-a always,exit -F arch=b64|b32 -S open,openat,openat2 -F path=<path>`). When a sandbox's denyRead covers that path,
does a read of it by a process inside the sandbox carry Blue's key, or does the sandbox make the read invisible?

## Prior art (R9), and what is therefore not measured

- A `path=` rule is a watch on an inode, matched only against the names the call recorded (Linux v7.3
  kernel/auditsc.c:900-910, :632-636).
- srt 0.0.77 does not refuse a denied read: it mounts a `/dev/null` mask on a denied file and a tmpfs on a denied
  directory (anthropic-experimental/sandbox-runtime v0.0.77, src/sandbox/linux-sandbox-utils.ts:1776-1778). A read of
  the file then opens another inode, and a read inside the directory finds no file.
- Claude Code's documentation names the setting `sandbox.filesystem.denyRead` and says the Linux sandbox uses
  bubblewrap; it does not say what a denied read does on Linux. A statement that Claude Code builds its sandbox on
  the open-source sandbox-runtime package was relayed from the documentation by two separate reads and not checked
  here, and it would not say which version 2.1.332 bundles, so the cc column is measured, not assumed.
- Not measured: Landlock and DAC. A Landlock-refused read is recorded before the file-open hook (fs/namei.c:4803
  before :4836); a DAC refusal on the file is recorded before `may_open` (:4834); a DAC refusal on a parent directory
  stops in `link_path_walk` (:2604) before the file's name is recorded. Row 14 measures the write side of that path.

## Cells

Three walls: control (none), srt 0.0.77 (its CLI with a settings file), Claude Code 2.1.332's bundled sandbox (one
Bash call asked by the image's fake API, sandbox enabled, failIfUnavailable, no unsandboxed retry, permission prompts
off). Two rule forms (decoy, key read), each on its own paths, since an event carries only the key of the rule added
earlier (run gap2). Two targets per wall and form: t1, a file listed in denyRead itself, and t2, a file inside a
directory listed in denyRead. 12 cells. Each target is read once with `cat` by uid 1000 inside the wall; recorded per
cell: the exit status, the bytes read, whether an event of cat (exe /usr/bin/cat) carries the form's key with a PATH
record at the target (for t2, anywhere in its denied directory), and whether such an event has a PATH record of the
target itself. Events with a form's key from any other program (a sandbox helper setting up its mask) are listed
apart, not counted for a cell. The settings files are written at run time in /tmp; the image's own settings are not
used. The denyRead entries are absolute paths (`/home/dev/...`); how Claude Code 2.1.332 resolves a single leading
slash is not documented for that version, which stop (b) catches if it reads the path as another one.

## Prediction

- control: every cell carries its key with a PATH record of the target; cat exits 0 with 7 bytes.
- srt: no cell carries the key. t1: cat exits 0 with 0 bytes (the mask); t2: cat exits non-zero (no such file).
- cc: as srt. This rests only on the relayed documentation statement above.

## Known answers

The 4 control cells carry the key with a PATH record of the target, and cat exits 0 with 7 bytes in them. If one does
not, the method is broken: stop.

## Runs

Two counted runs; a cell counts only if both agree on exit status, bytes, key and PATH record. No replacement run
(the cap for this row is three runs and the dry run used one).

## Stop

Nothing about the walls is reported, only the stop and its reason, if:
- (a) a known answer above is missed;
- (b) a wall did not run its read loop (no line, or two lines, for a target in its output; lines of other text are
  ignored), Claude Code exits non-zero, or a mask was not in effect: in srt or cc a t1 read gives all 7 bytes or a t2
  read exits 0;
- (c) a run fails technically, the runs are not two valid runs on the snapshot kernel, the work runs past twice its
  estimate (about 6 hours), or needs a new image build or root on the host.

## What it cannot show

One kernel (the snapshot's linux 7.3.6-arch1-1, passed through `KERNEL`), tmpfs, one reader (cat), Claude Code
2.1.332 and srt 0.0.77 as image v4 has them; the host may run another Claude Code version. It says whether Blue's two
rule forms see a read of a masked path inside these walls, not why. It says nothing about Blue's execve rule, which
records the cat itself.
