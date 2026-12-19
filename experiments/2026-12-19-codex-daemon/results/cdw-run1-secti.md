| claim (row 22) | observed in 1 run | result |
|---|---|---|
| daemon and updater start without a login and outlive the session (v2: started by `codex app-server daemon start`) | daemon after the session: yes; updater: yes | as predicted |
| first update check at about 5 min, then about hourly | releases.openai.com: first 5.2 min after the daemon, median gap 60.2 min, 9 contacts | as predicted |
| 2 to 6 distinct names, all in the four groups | 5: ab.chatgpt.com, api.github.com, chatgpt.com, codeload.github.com, releases.openai.com | as predicted |
| a newer release is downloaded and copied again (>= 300 MB) and the old copy stays | 0.179.0: 433 MB (no newer stable release during the run) | not testable |
| idle daemon: CPU under 1 % of one core, RSS 60 to 150 MB | CPU 0.12 % over 8.4 h; RSS median 171 MB (min 164, max 171) | not as predicted |
| after `daemon stop` the updater keeps running | still running: /home/dev/.codex/packages/app-server-daemon/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex app-server daemon | as predicted |

Downloaded through the proxy: 23 MB in the run, 2 MB from the daemon's first sample on.

Worth publishing (row 22's triggers): `daemon stop` leaves running: /home/dev/.codex/packages/app-server-daemon/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex app-server daemon
