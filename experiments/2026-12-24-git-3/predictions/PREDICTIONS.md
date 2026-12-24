# Predictions, written before the first run

Written 24 December 2026 after PRIOR.md, before any tool was started on any test repository.
I had read the issue titles in PRIOR.md, so the guesses marked (P) are informed by them and count for less.

Arms: `sha1` = control. `sha256` = the repository (or the dependency) is SHA-256.
`def256` = the repository is an ordinary SHA-1 one, but the user's git creates SHA-256 by default, as Git 3.0 will.
`def256` is run only for tools that fetch something.

Outcomes: WORKS, CLEAR (clear error), CONFUSING (confusing error), WRONG (silently wrong), CRASH.
A clear error is one that names the hash, the object format or SHA-256, so that a developer could search for the cause.

| Row | sha256 | sure | def256 | sure |
|---|---|---|---|---|
| git 2.98 status, log, diff, worktree, bundle, clone, fetch | WORKS | 98 % | WORKS | 95 % |
| git 2.34.1 and 2.43.0 read a SHA-256 repository made by 2.98 | WORKS | 90 % | - | |
| git: SHA-1 superproject adds a SHA-256 submodule | CLEAR | 85 % (P) | - | |
| git: fetch across formats | CLEAR | 97 % (P) | - | |
| git: preview build of 3.0, plain `git init` | gives sha256 and reftable | 90 % | - | |
| cargo, git dependency | CONFUSING | 65 % (P) | WORKS | 85 % |
| cargo package inside a SHA-256 repository | CONFUSING | 50 % | - | |
| npm, git dependency | WRONG or CONFUSING | 50 % | WORKS | 75 % |
| npm ci from the lock | CONFUSING | 45 % | WORKS | 75 % |
| pnpm (newest at least 7 days old) | CLEAR "Invalid git commit hash" | 80 % (P) | CONFUSING | 45 % |
| yarn 1 | CONFUSING | 55 % | WORKS | 70 % |
| yarn 4 | CONFUSING | 50 % | CLEAR (mismatched algorithms) | 45 % |
| bun | WORKS | 50 % | WORKS | 75 % |
| pip, tag | WORKS | 80 % | WORKS | 85 % |
| pip, full commit | WORKS with a warning | 55 % | WORKS | 85 % |
| uv | CLEAR (mismatched algorithms) | 65 % (P) | CLEAR (mismatched algorithms) | 60 % |
| Poetry (Dulwich) | CONFUSING | 55 % | WORKS | 85 % |
| setuptools-scm version | WORKS | 85 % | - | |
| Go, tag through GOPRIVATE | WORKS | 55 % | CLEAR (mismatched algorithms) | 40 % |
| Go, build stamp vcs.revision | WORKS, 64 characters | 85 % | - | |
| Composer | WRONG or CONFUSING | 55 % (P) | WORKS | 80 % |
| pre-commit, hook repository | CLEAR (mismatched algorithms) | 85 % (P) | CLEAR (mismatched algorithms) | 85 % (P) |
| pre-commit, run in a SHA-256 project | WORKS | 85 % | - | |
| lazygit, open, commits, diff | WORKS | 75 % | - | |
| lazygit, diff of the first commit | CONFUSING | 40 % (P) | - | |
| tig | WRONG or CONFUSING | 75 % (P) | - | |
| gitui | CONFUSING | 85 % (P) | - | |
| jj, open and log | CLEAR | 50 % (P) | - | |
| jj git clone | CLEAR | 50 % (P) | CONFUSING | 25 % |
| gh browse with a commit | WORKS | 70 % | - | |
| delta, diff and blame | WORKS | 75 % | - | |
| git-lfs | WORKS | 90 % (P) | - | |
| git-filter-repo | CRASH | 90 % (P) | - | |
| gitleaks, scan and ignore by fingerprint | WORKS | 85 % | - | |
| semantic-release, dry run | WORKS | 75 % | - | |
| starship | WORKS | 80 % (P) | - | |
| oh-my-posh | WORKS | 80 % | - | |
| gitoxide `gix` | WORKS | 75 % (P) | - | |

Overall guesses
- At least three tools stay broken for the user's old SHA-1 dependencies under the new default (60 %).
- At least one tool writes a truncated hash into a lock file without an error (35 %).
- Every lock file that is written at all refuses a different commit (75 %).
- `init.defaultObjectFormat=sha1` works against the 3.0 preview build (93 %).
