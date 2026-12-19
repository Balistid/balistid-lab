# Getting rid of the daemon, parts 2 and 3: result (runs cdw-zbavit2 on 0.173.0, cdw-zbavit3 on 0.179.0, 19 Dec 2026)

Predictions: PREDIKCE2.md, PREDIKCE3.md (frozen in ZAMEK2.sha256 before the runs; `sha256sum -c` passed in beh2.sh).
Times UTC from each run's `steps.txt`. Both runs: qemu rc 0, no FAIL.txt, step 1 had daemon=1 and updater=1.

| step | 0.173.0 | 0.179.0 |
|---|---|---|
| 1, after the session (0.179.0: + `daemon start`) | daemon 1, updater 1, 413,856 KiB | daemon 1, updater 1, 422,868 KiB |
| 2, recipe, 10 s later | daemon 0, updater 0, folders still there | same |
| 3, a new session, 1/2/3 min later | daemon 0, updater 0 | same |
| 4, `/etc/codex/requirements.toml` `daemon_updates = false`, new session (0.179.0: + `daemon start`), 1–6 min | daemon 1, updater 0 (0 of 53 samples) | daemon 1, updater 0 (0 of 36 samples) |

**My mistake in step 2:** the recipe ran as one `bash -c '…'` whose own command line contained the pattern of
`pkill -f "app-server daemon pid-update-loop"`, so pkill killed the updater and that shell too. `recipe.txt` ends after
`daemon stop`'s output with no "pkill rc" line, and the `rm -rf` of the three folders never ran: `dirs=3` and the
package size are unchanged in every later line. So the deletion part of the recipe is **not tested**. Anyone who copies
the recipe into a script hits the same trap; `pkill -f 'pid-update-loo[p]'` or the pid file avoid it.

What the runs do show, on both versions:
- `daemon_auto_start = false` + `daemon stop` + ending the updater leaves nothing running, and a new session brings
  nothing back for 3 minutes, even with the 414–423 MiB package still on disk.
- With `daemon_updates = false` in `/etc/codex/requirements.toml` (root), `codex features list` shows
  `daemon_updates … false`, the daemon still starts (by itself in 0.173.0, by `daemon start` in 0.179.0) and the
  updater never starts: in 0.179.0 `daemon start` spawned one process, against two in step 1.

Predictions: step 1 as predicted; step 2 "none of the three folders" not as predicted (recipe bug, not Codex);
step 3 as predicted; step 4 daemon back as predicted, "copies the package again" not testable (never deleted),
updater as predicted (it never started).
