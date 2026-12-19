# Getting rid of the daemon, part 2: the manual recipe and the admin policy (prediction, frozen before run cdw-zbavit2)

Lab, 19 Dec 2026, after cdw-zbavit1 (VYSLEDEK.md). Codex 0.173.0, one offline boot, no login, same setup.

1. A 180 s session: daemon and updater run (else the run fails).
2. The user-level recipe, as user dev:
   `codex features disable daemon_auto_start`; `codex app-server daemon stop`;
   `pkill -u dev -f 'app-server daemon pid-update-loop'`;
   `rm -rf ~/.codex/packages/app-server-daemon ~/.codex/app-server-daemon ~/.codex/app-server-control`.
3. A second 120 s session, then 3 minutes.
4. The admin path: `codex features enable daemon_auto_start` (back on), root writes `/etc/codex/requirements.toml`
   with `[features]` `daemon_updates = false`, a third 180 s session, then 6 minutes.

**Lab:**
- After step 2: no daemon, no updater, none of the three folders (90 %).
- After step 3: still none of them; nothing comes back with a new session (85 %).
- In step 4 the daemon starts again (80 %) and copies the package again (75 %); the updater either never starts or
  exits within 6 minutes of the session's end (65 %).
