# Changes before the first counted run (the predicted outcomes did not change)

1. 19 Dec 23:30, after dry run tele-dry-codex: the liveness pattern for codex ended in `codex$`, but the sampler cuts
   each argument at 120 characters, so the vendored binary's path ends in `…/bin/code` and the check failed although
   Codex's TUI was in 18 samples. Patterns now have no end anchor, are anchored at the first argument and judge the
   first three arguments (gemini may relaunch itself as `node <option> …/gemini.js`). Checked against the stored
   samples of tele-dry-codex: 18 samples match. guest-tele.sh da96c457… → 2d16ebb3…; ZAMEK.v1.sha256 kept.
2. Claude Code offline (tele-dry-claude): the TUI started ("Welcome to Claude Code v2.1.353") and exited after 5 s
   with "Unable to connect to Anthropic services … api.anthropic.com: EAI_AGAIN": with no network device the name
   lookup fails before our resolver is asked (dns.jsonl empty). An offline dry run cannot keep it alive for 3 samples;
   the install and the start are what it shows. Not changed: the counted runs have a network device.
3. 20 Dec 00:30, the claude pattern checked on a live process: a one-off offline boot (tele-argv-claude,
   `guest-argv.sh`, not counted) read /proc every 0.2 s while Claude Code ran. Its process has the command line
   `claude` (exe `…/@anthropic-ai/claude-code/bin/claude.exe`, the `claude` on PATH being a link to it); the pattern
   matches it and not `timeout … claude`. Nothing changed in guest-tele.sh.
4. 20 Dec 00:30, the order of the counted runs in beh-net.sh: claude default first, then codex default, codex off,
   claude off, gemini default, gemini off, so that a wrong claude pattern would show in the first minutes. The order is
   not part of the prediction. beh-net.sh is now in the lock.
5. 20 Dec 00:30, PREDIKCE.md's source for the Claude Code switch: the sentence that its name was found in the 2.1.353
   binary is replaced by a quote from the documentation. The lab does not read Claude Code's binary (Anthropic's terms
   forbid reverse engineering; decision of 20 Dec). The predicted outcomes are unchanged.
   PREDIKCE.md fd4d35b7… → see ZAMEK.sha256; ZAMEK.v2.sha256 kept.

- 20 Dec ~12:40, vyhodnot.py (not part of the lock; no counted result had been read with it): it counted a
  connection at "t" minus "s", believing the proxy logs a connection when it closes. proxy.py sets "t" when
  the connection opens (line 186) and "s" is its length (line 206), so the five session connections of
  tele-claude-default fell before the session. Now "t" as is; test_vyhodnot.py checks tele-claude-default
  (session: 5 connections, 18023 B up). Also: the version is read as the first x.y.z in version.txt (Claude prints
  "2.1.353 (Claude Code)"). Found by the lead's review.
