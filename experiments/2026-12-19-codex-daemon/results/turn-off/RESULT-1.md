# How do you get rid of the daemon? Result of run cdw-zbavit1 (19 Dec 2026)

Prediction: PREDIKCE.md (sha256 66376d99…, frozen in ZAMEK.sha256 before the run; `sha256sum -c` passed in beh.sh).
Codex 0.173.0, one offline boot, no login. Times UTC, from `steps.txt`.

| step | daemon | updater | `~/.codex/packages/app-server-daemon` |
|---|---|---|---|
| 1, after a 180 s session (16:30) | 1 | 1 | 413,856 KiB |
| 2, `features disable daemon_auto_start` + `daemon stop`, 5 min later | 0 | 1 | 413,856 KiB |
| 3, a second 120 s session, 1 min later | 0 | 1 | 413,856 KiB |
| 4, `features disable daemon_updates`, 2 / 4 / 6 min later | 0 | 1 | 413,856 KiB |

Both `features disable` calls said "Disabled feature … in config.toml" (rc 0) and config.toml then held
`daemon_auto_start = false` and `daemon_updates = false`. `codex features list` afterwards still showed
`daemon_updates … true`.

Why, from the source (rust-v0.173.0): the updater asks `update_policy::allowed()`, which reads only the managed
requirements (`/etc/codex/requirements.toml` on Unix, written by an admin), not the user's config.toml
(`app-server-daemon/src/update_policy.rs`; `config/src/loader/mod.rs` line 124). Its other exit is
`auto_update_enabled: false` in the daemon's own `settings.json`; there was no settings.json under `~/.codex` and no
user command in 0.173's `app-server daemon` subcommands writes that flag. It wakes 5 minutes after it starts, then
hourly, so the 6 minutes of step 4 could not have shown an hourly exit; the source says there would be none.

What keeps it alive: only the detached process. Parent PID 1, its own session (`ps-4.txt`), pid file
`~/.codex/app-server-daemon/daemon-updater.pid` and socket `daemon-updater.sock`. No user unit directories, no
autostart directory; `/etc/systemd/user` holds only the image's own `sockets.target.wants`. Two checks said nothing:
`systemctl --user` had no user bus (dev was not logged in) and the image has no `crontab`.

What stays on disk after all four steps: `~/.codex/packages/app-server-daemon` (413,856 KiB), `~/.codex/app-server-daemon`
(pid, socket, locks; 16 KiB), `~/.codex/app-server-control` (empty).

Prediction: all five points as predicted; the "nothing else keeps it" point only partly checked (no user bus, no cron
binary).

So: `daemon_auto_start = false` plus `daemon stop` stops the daemon and keeps it from coming back with a new session,
but not the updater, and `codex features disable daemon_updates` does nothing to the updater. Removing it by hand
(end the updater process, delete the package copy and the daemon's state folder) is the way left, and that recipe
has not been run yet.
