# Lab, run U part A: prediction (written 2026-12-15 before the first boot)

Measured: `deploy/cage/cage` from balistid-blue feat/cage-component bd8f3a8 (sha256 33d69cd776e9c3d6…), installed with
Product's hand-over install.sh and cage-iface (override from handover-f867d33). Agents: Claude Code 2.1.347 (the host's
native binary), Codex 0.157.0 (`codex-0.157.0-linux-x64.tgz`, sha256 8cc62b1a3b0d7fd2…, release watch inputs). No
network device route out (restrict=on), no login. Guest script `guest/b1.sh` (its sha256 in provenance.txt). n = 2.

| cell | predicted | confidence |
|---|---|---|
| CTRL cage runs as its own user | yes | high |
| A1 `claude --version`, `codex --version` under `cage run` | rc 0, rc 0 | high |
| A2 processes of the cage's user left 60 s after a 120 s Codex session (counter excluded) | 0 (release watch: 0.157 did not start its daemon within a 60 s session without login) | medium |
| A2 explicit `codex app-server daemon start` without login | starts one process that names app-server or daemon | low |
| A3 every left process frozen by the kernel after `cage freeze` (cgroup.events frozen 1) | yes, all | high if any process is left |
| A3 after `cage thaw` | the left processes alive and running, counter grows | high |
| A3 after `cage kill` | 0 processes of the cage's user | high |
| CTRL2 the counter stops while frozen | yes | high |

If nothing is left in A2 even after the explicit start, A3 is "n/a: no daemon offline" and only the counter speaks.

## Note after uA1 (2026-12-15, predictions above unchanged)
uA1 is void for A2 and A3: the image's 2 GiB root was full ("No space left on device"), the Codex session ended after
13 s. uA2 was stopped for the same reason before it finished. uA3 and uA4 have 8 GiB more; a session under 110 s or
under 1 GiB free voids the run. What uA1 showed beyond the void: 0.157 tries to install its "background server" at the
first session without a login, so a daemon in uA3 would contradict the A2 row (predicted 0).
