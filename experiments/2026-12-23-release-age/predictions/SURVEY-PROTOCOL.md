# Of the public repositories that set npm's release-age gate, how many build with an npm that ignores it? Protocol, 23 Dec 2026, before any file was read
Measured before (../vlastni, ../js): npm below 11.10.0 ignores `min-release-age`; npm 10.9.9 (Node 22.24.0) says nothing, npm 11.9.0 warns. Current Node 24 and 26 carry npm 11.21.3. Known at this point: only the search's total, 7,632 files named .npmrc.
## Sample
GitHub code search for `min-release-age` in files named `.npmrc`. The search returns at most 1,000 results a query, so it is split by size ranges of the file; every range, its count and the date are written down. Forks, archived repositories and copies of one owner are marked, not dropped; the main number counts one repository per owner. A sample from a search is not all of GitHub.
A file counts when it has an active line `min-release-age=<number above 0>` (comments and pnpm's `minimum-release-age` do not count; both are counted apart).
## What decides the npm version, per repository, default branch only
1. Which package manager: `packageManager`, lock files. A repository that uses pnpm, Yarn or Bun only is counted apart: npm's setting does nothing there (pnpm 12 and Bun do not read it; say per tool what is known).
2. GitHub Actions workflows that run npm install or npm ci: `node-version`, `node-version-file` (.nvmrc, .node-version, package.json engines or volta), a matrix, setup without a version, a container image; and any step that installs another npm (`npm i -g npm@...`, corepack, `packageManager: npm@...` with corepack enabled).
3. Without workflows: .nvmrc, .node-version, volta, Dockerfile `FROM node:`.
## Classes, one per repository
IGNORES: every install job resolves to an npm below 11.10.0. SOME: at least one does, at least one does not. APPLIES: all are 11.10.0 or newer. UNKNOWN: cannot be decided from the files (say why). NOT NPM.
A floating "22" or "lts/jod" means the newest 22 (npm 10.9.9); an exact version is looked up in nodejs.org/dist/index.json; "lts/*" is 24 or newer today; a matrix counts by its members.
Also: `npm ci` only (the lockfile decides, the gate has nothing to do in that job either way) is flagged, because then the gate matters on developers' machines, not in CI.
## Checks
The classifier is a script with tests written first. A second reader classifies 60 random repositories from the raw files without the script's answer; disagreements are reported and decided by reading. Shares come with n and a 95 % Wilson interval. Guess, written now by the lead: among npm repositories that can be decided, 30 % IGNORES or SOME (range 15 to 50).
## Rules
Reading only, through `gh-agent api`, within the rate limits. No repository or person is named in anything that leaves this machine; raw files stay here. Never open a file named .env; .npmrc may hold tokens: keep only the lines about release age, never store or print another line of it.
