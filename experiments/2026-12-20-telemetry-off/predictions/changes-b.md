# Part b: what the dry runs showed, and changes before the first counted run

- Dry runs (offline, not counted; guest-tele.sh 97f8a693…, ZAMEK.dry.sha256): tele-b-dry-opencode and
  tele-b-dry-copilot both had the tool's process in 18 samples of the session and nothing left after it. The 0.2 s
  /proc reads (`argv-fast.txt`) show opencode as `opencode` (exe …/opencode-ai/bin/opencode.exe) and Copilot as
  `node /usr/local/bin/copilot`, which starts `…/@github/copilot-linux-x64/copilot`; both match their patterns.
  opencode also started `npm list` in its first seconds.
- The first dry opencode boot, at night, stopped when the machine slept; its folder is kept as
  tele-b-dry-opencode-preruseno and was not used.
- After the dry runs, before any counted run: the Copilot switch, taken from the tool's own `copilot help environment`
  of 1.0.129 (stored in `zdroje/`), replaced a placeholder that failed "off" runs. guest-tele.sh 97f8a693… → a8efa3b1….
  Nothing else in the guest script changed. The prediction (PREDIKCE.md) was written after the dry runs and frozen
  with that change in ZAMEK.sha256.

- 20 Dec ~12:40, vyhodnot.py (not part of the lock; no counted result had been read with it): it counted a
  connection at "t" minus "s", believing the proxy logs a connection when it closes. proxy.py sets "t" when
  the connection opens (line 186) and "s" is its length (line 206), so the five session connections of
  tele-claude-default fell before the session. Now "t" as is; test_vyhodnot.py checks tele-claude-default
  (session: 5 connections, 18023 B up). Also: the version is read as the first x.y.z in version.txt (Claude prints
  "2.1.353 (Claude Code)"). Found by the lead's review.
