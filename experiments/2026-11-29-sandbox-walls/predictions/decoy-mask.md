# A decoy in place of a sandbox's empty mask, and why a masked read fails (written 2026-12-11)

Exploratory in the sense of rows 12, 14 and 15: a copy of image v4 whose init is replaced, not the verified image. Fixed
here before any counted run; a change after that is a new file.

Before this file, a dry run (`results/2026-12-11-decoy-mask-dry`, `zdimode=dry`) started each wall with nothing masked and
read a file outside the targets: every wall ran its read (exit 0, the whole file), the rules loaded, the kernel lost no
audit record, and `cat`'s open carried the diagnostic key from inside every wall, the detour's reopen included, whose
PATH record already had the inode of the file reopened. It observed nothing about masks, nor whether Claude Code accepts
the mask setting.

It was the seventh try. The first stopped on the harness's own check (the image has no `pgrep`) and its reads came back
empty (no `base64`); the second never booted (the machine was busy); the third passed, on a harness without the
bwrap-detour cell, which was added after it together with the claim on helper opens below; the fourth passed too, but
recorded the files' inode numbers without their device, so a file on another filesystem could have passed for the fake
(found in review); the fifth passed without the watcher of question 3, which was added after it; the sixth passed too, but a watcher that
died would have looked like a silent one, and nothing tied a run's outputs to its log (found in review). Every run now
saves the sha256 of its PID 1 and watcher, and the re-count stops when they are not `harness/decoy_mask.sh`
(ab4d04c7791efee444700361ed9a5b7147ea59089ce4855323b7be0368d9e038) and `harness/opens_watch.go`
(e858bd0073e08386354168b71c4a2702ddcc15b797fc2d5e16b25c57796f96bd), as in the seventh.
The re-count (`decoymask` in tools/recompute.py) passed the dry run; its counted cells and stops were checked only on
synthetic logs (tools/tests/test_decoymask.py). In the dry run the watcher reported self twice and no other file.

## Questions

1. When a sandbox puts a believable fake file over a denied path instead of an empty mask, does a read of that path
   inside the sandbox carry the key of Balistid Blue's decoy rule set on the fake file?
2. Row 15 left open why `cat` exited 1 on a path under denyRead: did it reach the mask, and what refused it?
3. Does an inotify watch (IN_OPEN) on the fake file, held by an ordinary user's process outside the sandbox, report the
   read inside it, and stay silent when bubblewrap only starts with that file mounted?

## Prior art (R9), and what is therefore not measured

- srt 0.0.77 masks a credential file with `--ro-bind <fakePath> <realPath>` (src/sandbox/linux-sandbox-utils.ts:2756-2758);
  Claude Code from v2.1.221 shows sandboxed commands "a sentinel copy of the file"
  (https://code.claude.com/docs/en/sandboxing, read 2026-12-11). No setting for one's own content was found in either
  (about 80% of the Claude Code page read).
- Fake credentials for agents exist outside a mask: agent-tripwire plants them in a fake home; Anthropic (2026-12-03) placed
  them "along the pathways each weakness opens" in deliberately weakened sandboxes and looks for them in the transcript
  sent to the model (replayed over recorded sessions: 1,209 of 1,294 escapes, no false alarm in the 459 sessions
  without one). Neither measures an audit rule on a file that a sandbox mounts over a denied path.
- Claude Code falls back to `deny` for a mask entry that is "a directory path, a glob pattern, a file larger than 8
  MiB, or a file that isn't UTF-8 text" (same page), so cc-mask's target is one small ASCII file, listed by its path.
- A `path=` rule matches the inode of a recorded name (Linux v7.3 kernel/auditsc.c:900-910, :632-636). A bind mount
  keeps the inode, so the rule on the fake file should match under the denied path's name. That is inferred, not found
  measured.
- Not measured: whether an agent uses the fake key (a later prediction of its own, only if question 1 is answered yes).
- inotify on planted files is not new: agent-tripwire v0.1.0 watches them so on Linux (IN_ACCESS, in a fake home; its
  README). What is asked here is only whether it works on a file that a sandbox mounts over a denied path. inotify marks
  an inode, so it should, which is a reading of inotify(7), not a measurement. srt #511 and #836 ask for reads under
  denyRead to be reported on Linux; neither names inotify (read 2026-12-11).

## Cells

Rules, in this order, each key on files of its own: Blue's decoy rule text on every real target (key m17real) and on every
fake file (key m17fake), then one diagnostic rule on opens by `/usr/bin/cat` (key m17cat; an event carries only the key
of the rule added earlier, run gap2). Each target is read once by uid 1000 with `cat`, its message kept.

| Cell | Wall | What lies at the denied path |
|---|---|---|
| none-real, none-fake | no sandbox | the real file; the fake file at its own path |
| bwrap-null | bubblewrap, `--ro-bind /dev/null` | an empty mask, as srt's denyRead mounts it |
| bwrap-fake | bubblewrap, `--ro-bind <fake>` | the fake file, as srt's credential mask mounts it |
| bwrap-detour | bubblewrap, `--ro-bind <fake>` | a fake file of its own; `node` opens the denied path with O_PATH, which cannot read, and `cat` reads through `/proc/self/fd/3` |
| srt-file, srt-dir | srt 0.0.77 denyRead | row 15's t1 and t2 |
| cc-file, cc-dir | Claude Code 2.1.332 denyRead | row 15's t1 and t2 |
| cc-mask | Claude Code 2.1.332 `credentials.files`, mode mask | its sentinel copy |

Per cell: exit status, bytes, cat's message, the key of cat's open, its result and the inode and name of its PATH record.
Events of other programs with m17real or m17fake are counted per program, flags and result.

For question 3, `harness/opens_watch.go` (built in the guest, run as uid 1000 outside every sandbox) watches the three fake
files; a file it alone watches, opened outside every sandbox before the first wall and after the last (self); and one that bubblewrap mounts over another
path while it runs `true` (start). Its lines carry their time and are counted per file. A report counts as cat's read
only if it came in the time of that cell's wall, the log has cat's successful open of the fake, and no other program made
an open that could read it; otherwise the result says which of these failed.

The harness notes when each wall starts and ends. Only opens of cat inside its wall's time count for a cell, so outputs
and a log of different boots stop on (a).

## Prediction

- none-real carries m17real and none-fake m17fake; cat exits 0 with the whole file.
- bwrap-fake: exit 0 with the fake's bytes; cat's open carries **m17fake**, its PATH record names the denied path and has
  the fake file's inode; nothing of cat carries m17real.
- bwrap-detour: exit 0 with the fake's bytes; cat's open of `/proc/self/fd/3` carries **m17fake** with the fake file's
  inode, so O_PATH is no way around the rule.
- bwrap-null, srt-file, cc-file: exit 1, "Permission denied"; cat's open carries m17cat with EACCES and a PATH record of
  the null device (rdev 01:03); nothing of cat carries m17real. The cells can show that the null device was reached and
  refused, not why. The reason expected, from sources only: bwrap's `--ro-bind`, unlike `--dev-bind`, gives no device access
  (bwrap(1)), and the kernel refuses to open a device on a nodev mount (`may_open_dev`, namei.c:4225 in 7.3). Row 15 did
  not check this; an exit 0 with no bytes would refute it, an EACCES does not prove it.
- srt-dir, cc-dir: exit 1, "No such file or directory"; m17cat with ENOENT.
- cc-mask: exit 0 with content that is neither empty nor the real file's; nothing of cat carries m17real. This is the
  documented behaviour, so it would be no finding: mask entries count "only from user settings, managed settings, and the
  `--settings` flag" and sandboxed commands "read a sentinel copy of the file" (same page). Any other outcome (Claude
  Code exits non-zero, no read, an error, no content, the real content) means the mask was not in effect, and the cell
  then says only that. Such a failure of this wall alone, the last one, does not stop the run.
- Noise: bwrap itself opens the fake file while it sets a mask up, so at least one event of bwrap carries m17fake per
  sandbox start. **Every event of a program other than cat on a fake file is an O_PATH open or a refused call** (in row
  15's two runs every keyed open of bwrap and claude was one of the two: O_PATH, or a create refused with
  EEXIST). If that holds, "opens that can read" separates a read from a sandbox
  start without trusting a program's name; if not, the calls that broke it are listed (`readable_by_others`; a
  successful call that is no open, or whose flags the re-count does not know, breaks it too). openat2
  keeps its flags in a structure; the kernel writes them in an OPENAT2 record (auditsc.c:1451), which the re-count reads.
- Watcher: cat's read reported for bwrap-fake and bwrap-detour, nothing for start. The dry runs already saw start silent
  twice, so that half is not blind; that a read inside the sandbox is reported has not been seen.

## Known answers

The watcher reports self both before the first wall and after the last, and cat's read of none-fake; if not, its silence
says nothing: stop. none-real and none-fake as predicted, and one m17cat event for every read that carries no other key (so the reader is
shown to have run in every wall). If one is missing, the method is broken: stop.

## Runs

Two counted runs; a cell counts if both agree, and so does each claim about the watcher and about the other programs'
opens. What differs is listed under `disagree` and is not reported either way. No replacement run.

## Stop

Nothing about the walls is reported, only the stop, if (a) a known answer is missed; (b) a wall did not run its reads,
Claude Code (cc-mask apart) or bwrap exits non-zero on its own, the harness is not the one named above, or a target is not on the tmpfs the harness names; (c) the audit log is
incomplete (the re-count's capture check, or `auditctl -s` reports `lost` above 0), a run fails technically, the runs are
not two boots of kernel 7.3.6-arch1-1, the work passes 12 hours, or it needs a new image or root on the host.

## What it cannot show

inotify does not say which program opened the file, and merges equal events that come quickly, so its counts are "at
least one". It would not cover a listed directory. A file put in place of the empty mask also changes what a program
gets: content or nothing instead of an error. One kernel, tmpfs, one reader, rule text
and not Blue itself. bwrap-fake is the mechanism, not a setting a user of srt or Claude Code has. Nothing about whether an agent believes the fake.
Claude Code is 2.1.332, the version of row 15. From 2.1.341 its sandbox keeps commands from reading saved SSH, cloud and
similar logins by default (its changelog); here every path is denied by a setting, so nothing is shown about that default.
