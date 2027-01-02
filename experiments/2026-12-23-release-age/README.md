# Your `min-release-age` may do nothing: check the npm that writes your lockfile

## In short
`min-release-age=7` in `.npmrc` tells npm to skip versions younger than seven days. npm older than 11.10.0 ignores it.

**Run `npm -v` wherever your lockfile gets updated:** your laptop, your teammates' laptops, the server your update bot runs on. If it says less than 11.10.0, `npm install -g npm@11` fixes it. Do not ask `npm config get min-release-age`: an npm that ignores the setting answers `7`. npm 11 runs on Node 20.17 and 22.9 or newer. A hosted bot has a waiting time of its own: [Renovate](https://docs.renovatebot.com/key-concepts/minimum-release-age/), [Dependabot](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference).

**CI matters less than you might think.** `npm ci` installs what the lockfile says and does not check the age, not even with a new npm. A plain `npm install` does the same with a version that is already in the lockfile.

<img src="results/npm.svg" width="480" alt="What npm does with min-release-age=7. npm 10, which comes with Node 20 and 22, ignores it and says nothing. npm 11 before 11.10, which comes with Node 24 before 24.14.1, ignores it; since 11.2 it prints a warning. npm 11.10 or newer, which comes with Node 24.14.1 and 26, obeys it when it picks a version.">

**pnpm, Yarn and Bun have settings of their own.** I put npm's line into a project of each. It did nothing, and none of them said so. [Old versions of pnpm and Bun](#old-versions-of-pnpm-yarn-and-bun) ignore even their own setting.

**It seems to be common.** About 3 in 10 of the public projects that have the setting, and whose npm I could tell, use an npm that ignores it in at least one place. That is a hint and not proof that anyone is unprotected: [how I counted](#public-projects-with-the-setting).

A new npm has gaps too: [which commands still install a young version](#which-commands-let-a-young-version-in).

## Check your own project
```
git clone --depth 1 --filter=blob:none --sparse https://github.com/Balistid/balistid-lab
git -C balistid-lab sparse-checkout set experiments/2026-12-23-release-age
pip install pyyaml
python3 balistid-lab/experiments/2026-12-23-release-age/check.py path/to/your/project
```

It reads GitHub workflows, Dockerfiles and version files, and lists where an npm older than 11.10 would ignore the setting. It changes nothing, runs nothing from your project and needs no network. What it prints looks like this:

```
OFF  `npm install some-package` with an npm older than 11.10: picks a version now, and nothing checks its age.
       release.yml (mac)
note `npm ci` with an npm older than 11.10: takes the lockfile as it is, and no npm checks the age here. What counts is the npm that writes the lockfile.
       test.yml (build)
```

**No line is no proof.** It finds old npm, it cannot show that the setting works. It does not see laptops, other CI systems, or installs inside a script or somebody else's action, and it does not check which folder's `.npmrc` an install reads. A fresh reader, an AI agent, tried to fool the first version with 50 made-up projects and often could, so this one no longer says "ok". It is built on the script that [counted public projects](#public-projects-with-the-setting).

## Which commands let a young version in
I set a gate of seven days and asked for a made-up package whose newest version was three days old. Each command ran three times:

<!-- commands -->
| what you run | npm 11.21 and 12.2 | pnpm 12.30 | Yarn 4.19 | Bun 1.5 |
|---|---|---|---|---|
| install without a lockfile, add, update | old version | old version | old version | old version |
| `npm ci` or install, the lockfile already has the young version | **young**, no message | error | **young**, no message | **young**, no message |
| `npx`, `pnpm dlx`, `yarn dlx`, `bunx` | old version | old version | old version | **young**, no message, if the setting is only in the project |
| the same, the tool is still cached from an earlier run | old version | old version | old version | **young**, no message, unless the setting is on the command line |
| `audit fix` | old version, says so | **young**, says so | no such command | **young**, says so |
<!-- /commands -->

So: put the setting in your user file too, not only in the project, and read what changes in a lockfile.

| tool | file in the project | seven days |
|---|---|---|
| npm | `.npmrc` | `min-release-age=7` |
| pnpm | `pnpm-workspace.yaml` | `minimumReleaseAge: 10080` |
| Yarn | `.yarnrc.yml` | `npmMinimalAgeGate: "7d"` |
| Bun | `bunfig.toml`, under `[install]` | `minimumReleaseAge = 604800` |

## Old versions of pnpm, Yarn and Bun
On 1 January 2027 I gave each tool its own setting for seven days and asked for electron, whose newest version was two days old ([script](harness/old_versions.py), [all 22 cases](results/old-versions.tsv)):

| tool | with its own setting |
|---|---|
| pnpm 9.15.9 and 10.15.1 | **young**, no message |
| pnpm 10.16.0 and 10.34.10 | old version |
| pnpm 10.34.10, 11.29.2, 12.31.0 or Corepack, and `packageManager` names pnpm 10.15.1 | **young**, no message about the setting |
| Yarn 4.9.4 | stops with an error |
| Yarn 4.10.3 | old version |
| Bun 1.2.23 | **young**, no message |
| Bun 1.3.0 | old version |

A new pnpm switches to the version that `packageManager` names, so it is that version that counts. `"engines": { "pnpm": ">=10.16.0" }` in the same `package.json` made every old pnpm stop with `ERR_PNPM_UNSUPPORTED_ENGINE`, also after a switch.

**It is rare in public projects.** I looked at 2,249 files that GitHub's search gave me for `minimumReleaseAge` ([script](harness/pnpm_pins.py)). Counting one project per owner, without forks, 985 have it turned on. 677 of them pin their pnpm exactly, and 17 of these, 2.5 %, pin one older than 10.16 ([versions](results/pnpm-pins.tsv)). For the other 308 I cannot tell. The search shows only 1,000 files at a time, so this is no random sample.

Each case ran once with this script, and most of them once before by hand with the same result. It uses the real registry, so the versions change from day to day.

## Public projects with the setting
On 23 December 2026 I searched GitHub for `.npmrc` files with `min-release-age` and found 5,612 public GitHub projects where it is turned on. A script read their workflows and version files and worked out which npm they use.

**An old npm.** I counted one project per owner. In 697 of 2,203 at least one build, or the Node version the project names, brings an npm that ignores the setting (31.6 %, 95 % interval 29.7 to 33.6 %).

Read that with care:
- In 477 of the 697, the workflows install the project only with `npm ci`, which normally does not check the age with any npm.
- In 279 of the 332 projects whose workflows use only an old npm, the workflows run just `npm ci`. Their CI loses nothing. The number shows which npm a project expects, and I cannot see the laptops where lockfiles are made.
- 1,096 more could not be decided, 612 of them because they pin none where the script looks; it does not count `engines` or `packageManager`. Had they all gone one way, the share would be between 21.1 and 54.3 %.

**The wrong setting.** Of all 5,612, 540 use pnpm, Yarn or Bun. In 241 of them I found no other age setting above 0 than npm's line, and in my test these tools ignored that line. I did not open the tool's own file in subfolders. Projects with a current pnpm still have some protection: it waits [one day by default](https://pnpm.io/settings/dependency-resolution#minimumreleaseage).

**How I checked the script.** The readers were AI agents. They saw the files of a project and not the script's answer.
- First round, 60 projects: in 41 both could tell whether an old npm is used, and they agreed in 38. This turned up two mistakes in the script. Both had made the number bigger. I fixed them, 31.8 % became 31.6 %, and I froze the script.
- Second round, 120 projects not seen before, 40 of each answer, all decided from workflows: they decided 118 and agreed with the script in all of them (95 % interval 96.8 to 100 %).

The second round did not test the projects left undecided, nor those decided from version files such as `.nvmrc`.

AI wrote the script as well, so both could share a mistake.

The [data](results/survey.csv) have no project names, and [the readers' answers](results/readers.csv) are there too. `python3 -I experiments/2026-12-23-release-age/harness/survey_numbers.py` counts every number of this section again, except those of the first round. The [protocol](predictions/SURVEY-PROTOCOL.md) is here, and so are the [scripts](harness/survey/): run `list.py`, `fetch.py`, `analyze.py`, with `gh` logged in, PyYAML, and nodejs.org's `index.json` saved as `data/node-index.json` beside them.

## What to do, and what the makers say
**The lockfile.** npm, Yarn and Bun install a young version that the lockfile already names. That is by design.
- npm's page on [the setting](https://docs.npmjs.com/cli/v12/using-npm/config#min-release-age) does not mention lockfiles. A maintainer does, in [npm/cli#9281](https://github.com/npm/cli/issues/9281): "npm ci installs the lockfile verbatim and doesn't perform resolution, so min-release-age has no effect." A [change to the docs](https://github.com/npm/cli/pull/9844) is open.
- [Yarn](https://yarnpkg.com/configuration/yarnrc): "Like the age gate, the check only runs when resolving a range: the versions already recorded in the lockfile are kept as they are."
- [Bun](https://bun.com/docs/pm/cli/install#minimum-release-age): "Versions already in `bun.lock` stay as they are."
- pnpm checks the lockfile again. Its page on [`trustLockfile`](https://pnpm.io/settings/dependency-resolution#trustlockfile) calls it "the supply-chain verification pass that re-applies `minimumReleaseAge`".

A colleague or a bot with an old npm can write a young version into the lockfile, and `npm ci` then installs it everywhere. Set the gate where lockfiles get written, and look at lockfile changes in review.

**bunx.** It does not read the setting from the project. [Reported](https://github.com/oven-sh/bun/issues/51010), and a [fix](https://github.com/oven-sh/bun/pull/51042) is open. The fix also names the cached tool: a gate in the user file "is not in the tree's name, so an ungated tree still runs". Until then: `bunx --minimum-release-age=604800 <tool>`.

**audit fix.** pnpm and Bun install the young fix and say so, npm keeps the old version and exits with 1. The table is about a direct dependency. For a dependency of a dependency it gives no reason and tells you to run `npm audit fix` again (tried on 30 Dec, 11.21.3 and 12.2.3). All three write it down:
- [npm](https://docs.npmjs.com/cli/v12/using-npm/config#min-release-age): it "keeps the package at its vulnerable version, warns that the fix was blocked, and exits with a non-zero code".
- [pnpm](https://pnpm.io/cli/audit): "`--fix` adds it to `minimumReleaseAgeExclude` in `pnpm-workspace.yaml` so it can be installed."
- [Bun](https://bun.com/docs/pm/cli/audit): "A fix that is newer than `--minimum-release-age` is still installed, marked `(newer than --minimum-release-age)`."

**Global installs with npm and pnpm.** They do not read the project's file, so `npm install -g` there took the young version. With the setting in the user file it took the old one. Both say it: [npm](https://docs.npmjs.com/cli/v12/configuring-npm/npmrc), "this file is not read in global mode", and [pnpm](https://pnpm.io/global-packages), which does "not read the caller project's `pnpm-workspace.yaml`".

## Which Node has which npm
From [nodejs.org/dist/index.json](https://nodejs.org/dist/index.json), read on 23 Dec 2026 ([the rows](results/node-npm.tsv)):

| Node | releases | newest npm in them | releases with npm 11.10.0 or newer |
|---|---|---|---|
| 20 | 41 | 10.8.2 | none |
| 22 | 39 | 10.9.9 | none |
| 24 | 35 | 11.21.3 | 15, since 24.14.1 (24 Mar 2026) |
| 26 | 24 | 11.21.3 | all |

I ran five old ones myself, and all installed the young version. npm 10.9.9, the one in Node 22.24.0, said nothing. Of npm 11, 11.0.0 and 11.1.0 said nothing, 11.2.0 and 11.9.0 warned: `npm warn Unknown project config "min-release-age"`. npm lists that as [new in 11.2.0](https://github.com/npm/cli/releases/tag/config-v10.1.0): "warn on unknown configs". Every Node 24 came with npm 11.3.0 or newer.

`npm config get min-release-age` does not tell you which kind you have. With the line in the project, 10.9.9, 11.0.0, 11.1.0, 11.2.0 and 11.9.0 answer `7` and ignore it, and 11.10.0 answers `null`, with the line and without it.

## Try one line yourself
Linux x64, bubblewrap and Python 3.12. The script downloads the tool, checks its sum and runs it in a box without a network, against a [made-up registry](harness/registry.py):

```
python3 -I experiments/2026-12-23-release-age/harness/run.py npm@12.2.3 frozen project
```

It prints what npm printed and which version got in. Without arguments it lists the other tools and commands.

## Who had parts of this before
- [Ravenstash](https://ravenstash.com/blog/minimum-release-age/), 2 Dec 2026: which npm knows the setting, lockfiles, and settings of sixteen tools. It ran more npm versions than I did, on 13 Dec, before me, and also says "Nobody can see who has it on". New here are the count of public projects and the test command by command.
- [Belchamber](https://tools.belchamber.us/articles/node/npm-12-install-scripts-and-release-age-cooldowns/), 27 Sep 2026: tried `npm ci` with a young version in the lockfile, and an npm 11.2 that ignores the setting.
- [Sascha](https://dev.to/sascha-ms/npm-minimum-release-age-a-cooldown-for-dependencies-7ll), 31 Oct 2026: tried `npm ci` and `npm install` with such a lockfile.
- [fullstack.school](https://fullstack.school/slopsquatting/), 11 Dec 2026: ran `npm install` with the setting on eleven package names. It refused the three that were only days old.
- Before this page came out I found no table of commands across the four tools. A search can miss one.

## Limits
- Three runs a cell on one Linux machine, versions as in the table: npm 12.2.3 and 11.21.3, pnpm 12.30.1, Yarn 4.19.0, Bun 1.5.0, with Node 24.24.0 for npm and Yarn ([sources and sums](harness/sources.json)).
- The registry is made up: two packages, no scopes, no signatures, and it always gives publication times. Not tried: workspaces, git dependencies, private registries, Windows, macOS.
- This page shows only some of the commands the [protocol](predictions/PROTOCOL.md) names.
- A first pass with a larger harness came before these runs and is not in the repository. This one was [written down](predictions/AMENDMENT.md) and locked before its first run, but with the first results known. So it repeats, it does not predict.
- Several first guesses ([locked](predictions/LOCKED.sha256) before any run) were wrong, among them: that Bun's `audit fix` would hold, that `bunx` would ignore the user file, that `npx` would run a cached young tool, that `bunx` would run one even with the setting on the command line, and that `pnpm dlx` would ignore a setting that is only in the project.
- The survey reads files. GitHub's search shows only a part of GitHub, and the script looks only at GitHub Actions: an install hidden in a script or a Makefile is not seen, and a version such as "22" counts as the newest 22.
- The survey's rules became stricter than its protocol while I looked at real projects: only installs of the project itself count, a job that names no Node gets the npm of GitHub's runner, and a project that calls somebody else's workflow is mostly left undecided.
- npm's line in projects of other tools was tried with the versions above and `install` only ([guess](predictions/AMENDMENT-2.md)). The projects may use other versions. A plain `install` with the young version already in the lockfile was added later. The first pass had tried this too, with all four tools, so [that guess](predictions/AMENDMENT-3.md) was not blind, although it says so for pnpm.
- Against the protocol: the young version is three days old, not one hour, and the outcome is what `node` loads afterwards.

## Corrected
24 December 2026: this page named only npm 11.9 as printing a warning. npm 11.2.0 prints it too, so npm warned earlier than the page let you think. I ran 11.0.0, 11.1.0 and 11.2.0 as well, and added `npm config get`.

## Status
Status: **exploratory**, 24 Dec 2026, row 39 of [RESEARCH.md](../../RESEARCH.md). The [runs](results/cells.jsonl) make the table and the picture: `python3 -I experiments/2026-12-23-release-age/harness/table.py`.
