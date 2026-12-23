# Amendment 1 to PREDICTION.md
Written 23 Dec 2026, 00:32 CET, before the first run, after an independent review of the method. No script and no prediction changes.

(a) envcheck cannot confirm "kept" for most settings with the sandbox on: it stops at keys it does not know, and without `allowUnsandboxedCommands: false` a command may
run outside. In a preview sample all 9 settings with the sandbox on would end as "could not test". So a low number of "all nine kept" says little about the sandbox. We report how
many of the sample have the sandbox on and how many of those were fully judged, and give result 2 only together with its worst case (untested counted as kept).
(b) The sample holds rules that name any .env file. About 5 % of the preview had no Read rule covering the top `.env`, only `.env.local`, `backend/.env` and the like, and the
top `.env` is the only file tried. We also report how many these are.
(c) Result 4 leaves out a setting if either call was untested, even if the other one got through. We also give the count with those included.
(d) "In the default mode most of these commands stop for approval" is too strong. Claude Code's documentation lists commands such as cat, echo and grep as running without a prompt.
The page says only what the documentation or our own runs carry.
(e) CmdNeedle is called ShellSieve since version 2 of the paper.
(f) Files with hooks or plugins are about half of the files with the rule in the preview (2,396 of 5,050), not a small rest. The result of the run is about the other half only. We also
count, without running anything, how many of the first half have a plugin or a hook that runs before a tool, because only those could keep a value back.
