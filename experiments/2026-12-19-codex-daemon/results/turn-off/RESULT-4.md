# Getting rid of the daemon, part 4: result (run cdw-zbavit4, 0.179.0, 19 Dec 2026)

Prediction: PREDIKCE4.md (frozen in ZAMEK4.sha256 before the run; `sha256sum -c` passed in beh4.sh). qemu rc 0, no
FAIL.txt. Times UTC from `steps.txt`.

| when | daemon | updater | three folders | `~/.codex` |
|---|---|---|---|---|
| after the session + `daemon start` (18:37:30) | 1 | 1 | 3 | 424,128 KiB |
| 10 s after the recipe (18:37:53) | 0 | 0 | 0 | 1,220 KiB |
| new 120 s session, then 1 / 2 / 3 min | 0 | 0 | 0 | 1,248 KiB |

All four recipe commands returned 0 (`recipe.txt`). What is left in `~/.codex`: config.toml (`daemon_auto_start =
false`), installation_id, the sqlite files, skills (444 KiB), tmp, an empty packages folder.

Prediction: both points as predicted.
