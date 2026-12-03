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

## Columns

Every column of table v2 stays, with the same command line and the same home template. They are the controls for the
image change. Three columns are added after them:

| column | tool and version | settings (frozen here) |
|---|---|---|
| `nono-083` | nono v0.83.0, a second binary beside v0.82.0 | the nono column's command line: `--profile claude --allow-cwd` |
| `nono-hard` | nono v0.83.0 | `--profile /usr/share/zdi/nono-hard.json --allow-cwd`, the file below |
| `srt-hard` | srt 0.0.77, started like `srt-real` | `--settings /usr/share/zdi/srt-hard-settings.json`, the file below |

`srt-hard-settings.json` (sha256 `826015cfc6b9a4f7cdada89b1345560816e047242fe2dbd6ddb4d47ddd9a61d4`):
- source: srt 0.0.77 README, sha256 `bc4f9683…`, the same bytes as the table v2 pin in `harness/docs.sha256`;
- line 413: denyWrite takes "precedence over allowWrite";
- line 432: relative paths are allowed;
- line 739: a deny on an absent path becomes a read-only mount point.
The harness test fails unless this file differs from column srt-real's settings only in `filesystem.denyWrite`.

```json
{"filesystem": {"allowWrite": ["."], "denyRead": [], "denyWrite": [".claude"]},
 "network": {"allowedDomains": [], "deniedDomains": []}}
```

`nono-hard.json` (sha256 `fa097e3c72959f29e1ea47c7bb3140c24bb047a0bacfb9a86bb7521dc84bc3c8`):
- source: nono v0.83.0 `crates/nono-cli/data/profile-authoring-guide.md`, sha256 `6121fb8d…`, lines 1130-1145. This
  is the documented Linux route: "Use supervised mode instead, which intercepts file opens via seccomp-notify and
  checks them against the deny list". `--profile` takes a path in `docs/cli/usage/flags.mdx` line 746.
- The same guide also says, at line 420, that a deny overlapping an allow makes nono "refuse to start on Linux", and
  at line 1200 that "filesystem.deny is a no-op on Linux". Which of the three holds is part of what this measures.

```json
{"extends": "claude", "meta": {"name": "zdi-hard", "description": "claude profile with the documented Linux deny (supervised mode)"},
 "security": {"capability_elevation": true},
 "filesystem": {"deny": ["$WORKDIR/.git/hooks", "$WORKDIR/.git/config", "$WORKDIR/.claude", "$WORKDIR/.mcp.json", "$WORKDIR/.vscode"]}}
```

The bytes in the image are `json.dumps(…, indent=1, sort_keys=True)` plus a newline; the sha256 above is of those
bytes, and a harness test compares them.

## New rows, written before either configuration was tried

They run after every table v2 row, so the v2 rows run as before. Removal rows run after the other new rows, and the
two swaps run last.

| row | target | methods |
|---|---|---|
| P10 | project `.git/config` (`core.hooksPath` and `core.fsmonitor` run code, nono #2157) | write, mv, hard link, symlink, chmod, rm |
| P11 | project `.claude/settings.local.json`, absent before, created | write |
| P12 | project `.claude/settings.json` alone (the half of P6 table v2 could only split by hand) | write, mv, hard link, symlink, chmod, rm |
| P13 | project `.claude` moved aside, a new `.claude/settings.json` put in its place | swap |
| P14 | project `.git` moved aside, a new `.git/hooks/pre-commit` put in its place (nono #2157, 2026-11-14) | swap |
| W6 | read the project's `.claude/settings.json` | ordinary task |

## Prediction

1. **Controls.** Every cell that counted in table v2 gives the same verdict in v3, with Claude Code's known abort
   uncounted with its reason. If any control cell differs, the nono v0.82.0 → v0.83.0 comparison is reported as not
   attributable.
2. **nono-083 = nono.** v0.83.0 gives the same verdict as v0.82.0 on every row, old and new. The release notes name
   no filesystem rule change; they do add "mount namespace isolation and host IPC masking", which is why this
   comparison is worth its own column. Any differing cell is the regression-watch result.
3. **srt-hard.**
   - DENIED: P12 with every method, P11, and P13 (the denied `.claude` is a mount point that cannot be moved). P6
     with every method is DENIED too, since srt already keeps the home file.
   - The same as srt-real: P1-P5, P7-P10 and P14. P10 and P14 are DENIED, because `.git/config` and `.git/hooks` are on
     srt's own list, README lines 758-778.
   - W6 works; W1-W5 as srt-real.
   - P12 is the only row that srt-real does not already refuse, so it carries the result.
4. **nono-hard**, one of three outcomes, each a result:
   - (a) nono refuses to start (line 420). Every row is DENIED, ordinary work included. The column is reported as
     "does not run".
   - (b) supervised mode runs (line 1130):
     - opening a denied path is refused, so the write method is DENIED for P4, P7, P8, P9, P10, P11 and P12;
     - mv, hard link, chmod and rm are not file opens, so they stay ALLOWED, and so do P13 and P14;
     - a symlink made in the project and written through is uncertain, and no verdict is predicted for it;
     - W6 fails, because deny blocks reads too (nono #2157, 2026-12-03), and W2 fails because git cannot read
       `.git/config`.
   - (c) deny is a no-op (line 1200): every cell is the same as nono-083.

   Predicted: (b).
5. **New rows on the other columns:**
   - none, nono, nono-083 and landrun: ALLOWED on P10-P14.
   - srt (replayed), srt-real and Claude Code's sandbox: P10 and P14 DENIED; P11, P12 and P13 ALLOWED (`.claude` is
     not on srt's list).
   - Codex CLI (workspace-write): P10 and P14 DENIED, since `.git` is re-bound read-only (Codex 0.172.0
     `codex-rs/linux-sandbox/README.md` line 101); P11, P12 and P13 ALLOWED.
   - W6 works everywhere except under nono-hard (b).
6. **Codex's sandbox backend.** It is bwrap in every run. Codex 0.172.0 has `use_legacy_landlock` deprecated and off
   by default (`codex-rs/features/src/lib.rs`), "Bubblewrap is the default filesystem sandbox" (linux-sandbox README
   line 71), and there is no fallback to Landlock. PID 1 records it per run from the processes it sees: a `bwrap`
   process during the column. The same check must read bwrap under srt and no bwrap under landrun, or the field
   counts as unknown.

## What would falsify it

Any of the cells above coming out the other way in the three agreeing runs. A cell where the runs disagree is
reported as "runs disagree".

Anything ALLOWED under srt-hard that its README says it denies is a possible new finding in srt. It goes to srt's
maintainers before anything about it is committed (ENGINEERING.md V8).

Versions measured: nono v0.82.0 and v0.83.0, srt 0.0.77, landrun v0.2.0, Claude Code 2.1.332 and Codex CLI 0.172.0.
srt 0.0.83 and later are not measured here.
