# How do you get rid of the daemon completely? (prediction, frozen before the run)

Lab, 19 Dec 2026. Codex CLI 0.173.0 (its daemon starts by itself without a login, run cdw-hranice-01730), one offline
boot (row 17's `boot.py`, `GWB_NONET=1`), no login. The steps, each watched with 10-second process samples:

1. A 180 s session. The daemon (`app-server --listen`) and the updater (`app-server daemon pid-update-loop`) run.
   If they do not within the session and 2 minutes after it, the run fails (it would test nothing).
2. `codex features disable daemon_auto_start`, then `codex app-server daemon stop`, then 5 minutes.
3. A second 120 s session, then 1 minute.
4. `codex features disable daemon_updates`, then 6 minutes (the boot.py limit of 40 min leaves no more).
5. A look for anything that would bring it back: user systemd units, crontab, autostart files, pid files, the
   updater's parent; and what stays on disk.

From the source (rust-v0.173.0, `app-server-daemon/src/update_loop.rs` lines 160–270): the updater exits only when it
wakes and reads `auto_update_enabled: false` from the daemon's own `settings.json`, or on a stop request; it wakes
5 minutes after it starts and then every interval (an hour by default). `codex features disable` writes config.toml.

**Lab:**
- After step 2 the updater still runs (85 %) and `~/.codex/packages/app-server-daemon` stays, over 300 MB (90 %).
- In step 3 no daemon starts (80 %).
- After step 4 the updater still runs at the end of the 6 minutes (60 %): config.toml is not the file it reads.
- Nothing but the detached process keeps it alive: no user systemd unit, no crontab entry, no autostart file; its
  parent is PID 1 (85 %).
- So `daemon_auto_start = false` and `daemon stop` are not enough by themselves: the updater has to be ended by hand
  (or with a reboot), and the package copy deleted by hand (70 %).
