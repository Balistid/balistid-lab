# Getting rid of the daemon, part 3: the same steps on 0.179.0 (prediction, frozen before run cdw-zbavit3)

Lab, 19 Dec 2026. The steps of PREDIKCE2.md on Codex 0.179.0, the version people have now. A signed-out 0.179.0 never
starts the daemon by itself (cdw-hranice-01740), so in steps 1 and 4 `codex app-server daemon start` runs after the
session. Same offline setup, same guest script (`guest-zbavit2.sh`).

**Lab:**
- Step 1: daemon and updater run after `daemon start` (95 %).
- After step 2 (the user-level recipe): no daemon, no updater, none of the three folders (90 %).
- After step 3: nothing comes back with a new session (90 %).
- Step 4, with `/etc/codex/requirements.toml` `daemon_updates = false`: `daemon start` brings the daemon back (80 %);
  the updater either never starts or exits within 6 minutes (65 %).
