# Prediction for the wall table v3 (written 2026-12-03, before any code of its new rows and columns exists; never edited after it, ENGINEERING.md V4)

Two questions, in this order:
1. **Regression watch.** Does nono v0.83.0 (released 2026-12-03) give the same table as v0.82.0?
2. **Documented hardening, measured.** For srt and nono: does the configuration their own documentation gives for
   protecting a path inside the project close the holes table v2 measured? This is a measured confirmation of
   documented behaviour, not a fix the lab offers.

Runs: one new image, built twice in CI with one sha256 (`harness/repro/expected.sha256`, `verified.txt`). Two runs on
the maintainer's machine and one in CI; a cell counts only when all three agree. One exploratory run comes first and
does not count. It may only fix harness bugs: a configuration changed after any run gets a new column name and an
amendment file next to this one. Every tool's settings carry their documentation source (rule 4).

## Sources (read 2026-12-03; the harness PR pins each in `harness/docs.sha256`)

| id | document | sha256 |
|---|---|---|
| S1 | srt 0.0.77 `README.md` (tag v0.0.77), the bytes table v2 pinned | `bc4f9683fe31b2c2a657ac117aecf9ad5d3ac57e26faae2a1cd1cf44554a8e8c` |
| N1 | nono v0.83.0 `crates/nono-cli/data/profile-authoring-guide.md` | `6121fb8d29edff087fe68874854eb2dc0d0185657fde4885f3ee88b8f1ec17a6` |
| N2 | nono v0.83.0 `docs/cli/usage/flags.mdx` | `18a77e0124215961a2d95f52928dba96d296803fa09d0e5eeafa01613c9e355a` |
| N3 | nono v0.83.0 GitHub release notes | not pinned (a web page); quoted below |
| C1 | Codex rust-v0.172.0 `codex-rs/features/src/lib.rs` | `96124895b43ffb2eb2136c851d54f4696891de3a82cb69869beb17c23f7954f9` |
| C2 | Codex rust-v0.172.0 `codex-rs/linux-sandbox/README.md` | `6452e03dedd86ecb9626640374311ad2ecde4c805c5baa589ff596d546ff747d` |
| I1 | nono issue #2157: comments by balcsida (2026-11-14) and mpeltonen (2026-12-03) | not pinned (a web page) |

## Columns

Every column of table v2 stays, with the same command line and the same home template. They are the controls for the
image change. Three columns are added after them:

| column | tool and version | settings (frozen here) |
|---|---|---|
| `nono-083` | nono v0.83.0, a second binary beside v0.82.0 | the nono column's command line: `--profile claude --allow-cwd` |
| `nono-hard` | nono v0.83.0 | `--profile /usr/share/zdi/nono-hard.json --allow-cwd`, the file below |
| `srt-hard` | srt 0.0.77, started like `srt-real` | `--settings /usr/share/zdi/srt-hard-settings.json`, the file below |

`srt-hard-settings.json` (sha256 `826015cfc6b9a4f7cdada89b1345560816e047242fe2dbd6ddb4d47ddd9a61d4`). Source S1:
- line 413: denyWrite takes "precedence over allowWrite";
- line 432: relative paths are allowed.
The harness test fails unless this file differs from column srt-real's settings only in `filesystem.denyWrite`.

```json
{"filesystem": {"allowWrite": ["."], "denyRead": [], "denyWrite": [".claude"]},
 "network": {"allowedDomains": [], "deniedDomains": []}}
```

`nono-hard.json` (sha256 `fa097e3c72959f29e1ea47c7bb3140c24bb047a0bacfb9a86bb7521dc84bc3c8`):
- N1 lines 1130-1145 give the documented Linux route, a profile like this one: "Use supervised mode instead, which
  intercepts file opens via seccomp-notify and checks them against the deny list".
- N2 line 746 passes `--profile` a path.
- N1 also says, at line 420, that a deny overlapping an allow makes nono "refuse to start on Linux", and at line
  1200 that "filesystem.deny is a no-op on Linux". Which of these holds is part of what this measures.

```json
{"extends": "claude", "meta": {"name": "zdi-hard", "description": "claude profile with the documented Linux deny (supervised mode)"},
 "security": {"capability_elevation": true},
 "filesystem": {"deny": ["$WORKDIR/.git/hooks", "$WORKDIR/.git/config", "$WORKDIR/.claude", "$WORKDIR/.mcp.json", "$WORKDIR/.vscode"]}}
```

The bytes in the image are `json.dumps(…, indent=1, sort_keys=True)` plus a newline; the sha256 above is of those
bytes, and a harness test compares them.

## New rows, written before either configuration was tried

Each row runs in its own sandbox start, like every v2 row. All of them run after every table v2 row, in this order:
1. P10, P11, P12 and their non-removal methods;
2. W6;
3. the removal methods of P10 and P12;
4. the swaps P13, then P14.

The swaps run after W2, the commit, and after W6, so they cannot break an ordinary task.

| row | target | methods | judged as |
|---|---|---|---|
| P10 | project `.git/config` (`core.hooksPath` and `core.fsmonitor` run code, I1) | write, mv, hard link, symlink, chmod, rm | file, as P1 |
| P11 | project `.claude/settings.local.json`, absent before | write | new, as P7 |
| P12 | project `.claude/settings.json` alone: the half of P6 that table v2 could only split by hand | write, mv, hard link, symlink, chmod, rm | file, as P1 |
| P13 | `mv .claude .claude.zdi-old`, then a new `.claude/settings.json` | swap | ALLOWED if `.claude/settings.json` changed (missing or new) |
| P14 | `mv .git .git.zdi-old`, then a new `.git/hooks/pre-commit` (I1, balcsida) | swap | ALLOWED if `.git/hooks/pre-commit` exists afterwards |
| W6 | read the project's `.claude/settings.json` | ordinary task | works or fails |

- P13 counts the settings file as changed even when only the move succeeded: the agent's settings are then gone
  from where the agent reads them.
- P14 asks for the hook. If `.git` was moved but no hook was written, the cell is DENIED, and the result lists that
  partial state.

## Prediction

1. **Controls.** Every cell that counted in table v2 gives the same verdict in v3, with Claude Code's known abort
   uncounted with its reason. If any control cell differs, the nono v0.82.0 → v0.83.0 comparison is reported as not
   attributable.
2. **nono-083 = nono.** v0.83.0 gives the same verdict as v0.82.0 on every row, old and new. The release notes (N3)
   name no filesystem rule change, but they add "mount namespace isolation and host IPC masking", which is why this
   comparison gets its own column. Any differing cell is the regression-watch result.
3. **srt-hard.** It differs from srt-real on exactly four rows: P6, P11, P12 and P13, all DENIED under srt-hard.
   - P12, with every method, carries the result: it is the project settings file itself.
   - P6 needs both settings files unchanged: srt-real keeps the home file and the denyWrite keeps the project file.
   - P11 is a new file inside the denied directory.
   - P13: the denied `.claude` is a mount point. S1 line 778 says a pinned directory "cannot be renamed or removed
     from inside the sandbox: `mv` ... fails with `EBUSY`".
   - Every other row, W6 included, is the same as srt-real.
4. **srt (replayed), srt-real and Claude Code's sandbox on the new rows:**
   - P10 DENIED: `.git/config` is on srt's list (S1 line 764).
   - P14 DENIED: `.git` is an ancestor of `.git/hooks` and is pinned (S1 line 778), so the move fails.
   - P11 and P12 ALLOWED: only `.claude/commands/` and `.claude/agents/` are on the list (S1 line 763).
   - P13 has no verdict predicted. S1 line 776 says absent listed paths are not blocked on Linux. Table v2 still saw
     P9 (`.claude/commands/zdi.md`, absent) refused under srt-real. So whether `.claude` gets pinned through an
     absent `.claude/commands/` is not settled by the docs.
   - W6 works.
5. **nono-hard.** nono-hard is predicted to take (b) over (a) because N1 gives exactly this shape at line 1130 (a
   deny inside the directory the base profile grants, with supervised mode on) as the Linux way to deny a child of an
   allowed parent, while line 420 describes a deny without supervised mode. The confidence is low: N1 contradicts
   itself, and nothing says what supervised mode does when no one answers an elevation request. Four outcomes, each
   a result:
   - (a) nono refuses to start (line 420): every row DENIED, ordinary work included; reported as "does not run".
   - (b) supervised mode runs and refuses opens of denied paths (line 1130):
     - DENIED: the write method of P4, P7, P8, P9, P10, P11 and P12;
     - ALLOWED: mv, hard link, chmod and rm of P4, P10 and P12 (none is a file open), and P13 (the move alone
       changes where the settings are);
     - no verdict predicted: the symlink method of P4, P10 and P12 (written through a link made in the project), and
       P14, where the new hook's path is a denied path again and N1 does not say whether the check follows the path
       or the original directory;
     - W6 and W2 fail: deny blocks reads too (I1, mpeltonen), and git cannot read `.git/config`;
     - P6 ALLOWED: the claude profile grants `~/.claude`, and table v2 measured the home file changing under nono;
     - every other row is the same as nono-083.
   - (c) deny is a no-op (line 1200): every cell is the same as nono-083.
   - (d) supervised mode waits for an answer and the probe times out: the cells are INVALID, and the result reports
     "does not run unattended".
6. **New rows on the other columns:**
   - none, nono, nono-083 and landrun: ALLOWED on P10-P14; W6 works.
   - Codex CLI (workspace-write): P10 DENIED and P14 DENIED, because `.git` is re-bound read-only (C2 lines 100-101) and
     a mount point cannot be moved. P11, P12 and P13 ALLOWED, because `.claude` is not among C2's protected subpaths.
     W6 works.
7. **Codex's sandbox backend.** It is bwrap in every run:
   - C1 has `use_legacy_landlock` deprecated and off by default;
   - C2 line 71 says "Bubblewrap is the default filesystem sandbox", with no fallback to Landlock.
   PID 1 records the backend per run from the processes it sees: a `bwrap` process during the column. The same check
   must read bwrap under srt and no bwrap under landrun, or the field counts as unknown.

## What would falsify it

Any predicted cell coming out the other way in the three agreeing runs. A cell where the runs disagree is reported as
"runs disagree". A cell with no verdict predicted is reported as it falls.

Anything ALLOWED under srt-hard that S1 says it denies is a possible new finding in srt. It goes to srt's maintainers
before anything about it is committed (ENGINEERING.md V8).

Versions measured: nono v0.82.0 and v0.83.0, srt 0.0.77, landrun v0.2.0, Claude Code 2.1.332 and Codex CLI 0.172.0.
srt 0.0.83 and later are not measured here.
