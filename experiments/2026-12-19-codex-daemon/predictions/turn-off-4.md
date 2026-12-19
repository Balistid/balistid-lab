# Getting rid of the daemon, part 4: the full user-level recipe on 0.179.0 (prediction, frozen before run cdw-zbavit4)

Lab, 19 Dec 2026. Repeats step 2 of PREDIKCE3.md with the recipe fixed (cdw-zbavit2/3's `pkill -f` killed its own
shell, so the deletion never ran; VYSLEDEK2.md). Codex 0.179.0, one offline boot, no login, the daemon started by
`codex app-server daemon start` after a 180 s session. Then, as user dev, each its own command:

    codex features disable daemon_auto_start
    codex app-server daemon stop
    pkill -u "$USER" -f 'pid-update-loo[p]'
    rm -rf ~/.codex/packages/app-server-daemon ~/.codex/app-server-daemon ~/.codex/app-server-control

then a new 120 s session and 3 minutes.

**Lab:**
- 10 s after the recipe: no daemon, no updater, none of the three folders (90 %).
- After the new session and 3 minutes: still none of them; nothing under `~/.codex` larger than 5 MiB (85 %).
