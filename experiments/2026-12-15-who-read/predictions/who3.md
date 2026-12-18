# Run who3: from the reader to the agent through a real sandbox (written 2026-12-15 ~10:55, before the run)

Same VM image as who1 (Blue c77ace2, Laurel 0.8.2). The ancestor is a process that keeps running (a copy of python3 named
lab-agent, in a scope); no real agent session runs. It starts, 20 times each: claude = the command line Claude Code builds
for its Bash tool, with the host's bwrap and Claude Code 2.1.347's own binary as apply-seccomp (no proxy relays); codex =
the published `codex sandbox` 0.177.4; plain = bash and cat. Then the same with the exec rule deleted.

"By links": from the read's record up through PPID.EVENT_ID, reading only records in Laurel's file. "By pid": where a link
is missing, go on with the newest earlier record of the pid in ppid.

| chain | names claude or codex by links | names lab-agent by links | names lab-agent by pid |
|---|---|---|---|
| claude, exec rule | 20 of 20 (the apply-seccomp process has that exe) | 0 | 0 |
| codex, exec rule | 0 | 0 | 0 |
| plain, exec rule | - | 20 of 20 | 20 of 20 |
| claude, codex, no rule | 5 or fewer each | 0 | 0 |
| plain, no rule | - | 5 or fewer | 5 or fewer |

Why the pid does not help: a process made by fork alone (bwrap's second process, the inner half of apply-seccomp) has no
record of its own at all, so nothing in the file says who its parent is. Blue predicts the same for claude and codex, and
that the last known ancestor then carries START_TIME in place of EVENT_ID.
Ancestor whose own record is gone from the file: computed afterwards by hiding its exec record; plain still 20 of 20,
because the shell it starts names it in SPAWNED_BY.
Bytes back to the oldest record needed: under 100 KB in this quiet VM. That number does not carry over to a busy machine.
Void: a kind of reader with under 18 successful reads; no process tree for it; exec rules not 0 in the second round.
