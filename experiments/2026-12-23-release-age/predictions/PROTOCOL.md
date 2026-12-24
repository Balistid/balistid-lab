# Does the release-age gate hold on every command? Protocol, 23 Dec 2026, before any run
Question a user has: "I set my package manager to refuse packages younger than 7 days. Which commands still install a package published an hour ago, without telling me?"
Prior art (three web searches, 23 Dec 2026): many guides on how to set it, no command-by-command measurement found; one unverified gist comment that npx and bunx skip it; single issues (pnpm 10008, npm 9277). Each builder searches the tool's own issues before calling anything new.

## Set-up
A made-up registry on 127.0.0.1 inside a bubblewrap box without a network. Made-up package names only. Packages do nothing: no install scripts, one file with the version number.
- `old-only`: 1.0.0, 30 days old. `mixed`: 1.0.0 30 days old, 1.1.0 one hour old, dist-tag latest = 1.1.0. `parent`: 1.0.0 30 days old, depends on mixed ^1.0.0. `fresh-only`: one version, one hour old. `tool`: like mixed, with a command, for npx, dlx, uvx.
- The registry gives publication times the way the real one does for that tool; check the format against the tool's documentation or source, and write down where. A second registry mode leaves the times out.
## Arms
gate off (control: must install the fresh version, or the row says nothing); gate set in the documented project file; in the documented user file; by variable or flag where documented. Seven days, in the unit the tool documents.
## Commands
fresh install without a lockfile; add; add an exact fresh version; update; install from a lockfile that already pins the fresh version; frozen or ci install; a transitive dependency; run-once (npx, pnpm dlx, yarn dlx, bunx, uvx, pipx where it applies); global install; audit fix where it exists; a warm cache that already holds the fresh version.
## Outcome per cell
The version found on disk, or executed for run-once, never the printed text: HELD (old version), REFUSED (error, nothing installed), FRESH (the young version got in), and whether the tool said anything. Three runs per cell in a clean home; disagreement is reported, not averaged.
## Judging
A FRESH cell is a gap only against the vendor's own words, quoted with URL. If the vendor documents the exception (lockfile installs often), the cell is "by design, documented". If the page is silent, "not documented".
Guesses per cell are written and hashed before the first run. Nothing leaves this machine.
