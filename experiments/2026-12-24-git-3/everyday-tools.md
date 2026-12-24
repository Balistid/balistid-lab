# Everyday tools with a preview of Git 3.0

Part of [git-3](README.md), which starts with CI systems.

Your old repositories keep working, and so does `git clone`. What breaks is a tool that runs `git init` and then fetches from an ordinary SHA-1 repository. I used 27 everyday tools with a preview of Git 3.0. With ordinary repositories, these stopped working:

- the first push of a new project to an empty SHA-1 repository,
- a git dependency in **uv**,
- hooks from a git repository in **pre-commit**,
- a git repository in **Composer**, for another reason.

**Before you upgrade, run these two lines:**

```
git config --global init.defaultObjectFormat sha1
git config --global init.defaultRefFormat files
```

With the first, documented since Git 2.47, the push, uv and pre-commit work again. Composer does not, and the two lines do not repair the Git LFS row [below](#working-inside-a-sha-256-repository). The second keeps the old way of storing branches: Git 3.0 changes that too, and jj and gitui could not open such a repository.

<img src="results/tools.svg" width="520" alt="Installing from a git repository with 12 package managers and pre-commit: which work with an ordinary SHA-1 repository under the 3.0 preview, and which with a SHA-256 repository under today's git. The lists are in the text below.">

If a repository itself is SHA-256, more breaks: Cargo, uv, Yarn, Composer and pre-commit could not install from it, and some tools go wrong without a word.

The cause was known before; what is new here is the table of everyday tools. "Git 3.0" is Git 2.98.0 built with `WITH_BREAKING_CHANGES`, not the release, which [has no date](https://git-scm.com/docs/BreakingChanges). Everything ran against a server on my own machine, not against GitHub.

## Ordinary SHA-1 repositories
<!-- old -->
| what you do, all with SHA-1 repositories | what git says under 3.0 | today's git with SHA-256 as default | 3.0 with the first line | upstream |
|---|---|---|---|---|
| `git init`, commit, push to an empty SHA-1 repository on a server | `the receiving end does not support this repository's hash algorithm` | **fails** | works | by design |
| `git init`, then `git fetch` of a SHA-1 repository, as scripts do | `mismatched algorithms: client sha256; server sha1` | **fails** | works | by design |
| uv 0.14.0, a git dependency | `mismatched algorithms: client sha256; server sha1` | **fails** | works | [#16007](https://github.com/astral-sh/uv/issues/16007) open, [PR #22533](https://github.com/astral-sh/uv/pull/22533) open, has conflicts |
| pre-commit 4.7.0, hooks from a git repository | `mismatched algorithms: client sha256; server sha1` | **fails** | works | [#3434](https://github.com/pre-commit/pre-commit/issues/3434) closed, will not be changed |
| Composer 2.11.4, a git repository, by tag | `cannot use bare repository` | works | **fails** | for SHA-256: [PR #13370](https://github.com/composer/composer/pull/13370) open; for Git 3.0: [#13459](https://github.com/composer/composer/issues/13459) |
| Composer 2.11.4, a git repository, by branch | `cannot use bare repository` | works | **fails** | [#13459](https://github.com/composer/composer/issues/13459) |
<!-- /old -->

No trouble with ordinary repositories: Cargo, Yarn 1, Yarn 4, npm, pnpm 12.30.1, Bun, pip, Poetry, Go and Bundler. `git clone`, jj and gitoxide could clone them too.

**npm and pnpm are not that safe with GitHub.** The server here was a plain git server, and there both used `git clone`. For GitHub they have another way: [pnpm fails with a private repository, npm with a pull request](README.md#npm-and-pnpm).

- **Why uv and pre-commit fail:** both make their own cache with a plain `git init` and fetch into it. The cache is then SHA-256 and the server is SHA-1. Your own scripts that do this fail in the same way.
- **uv:** a change is proposed. Its description says that the cache takes the format of the server, which should cure this too. I did not run it.
- **pre-commit:** a user [reported it](https://github.com/pre-commit/pre-commit/issues/3434) in March 2025, when only a setting of your own could cause it. The maintainer called it "self inflicted", closed it, and in February 2026 answered "no" to a proposed change. So plan with the first line above.
- **Composer:** Git 3.0 also refuses bare repositories that you did not name (`safe.bareRepository=explicit`), and Composer keeps such copies in its cache. It has code for this case, but in 2.11.4 it did not run. The same setting breaks it on today's git. With `safe.bareRepository=all` it worked on the preview. That turns a protection off, so set it for Composer only. This is about repositories that Composer copies with git; for GitHub it normally uses the API, which I did not test. [Reported](https://github.com/composer/composer/issues/13459) on 24 December.

## A SHA-256 repository as a dependency
<!-- new -->
| what fails, with today's git | what it says | upstream |
|---|---|---|
| uv 0.14.0, a git dependency | `mismatched algorithms: client sha1; server sha256` | [#16007](https://github.com/astral-sh/uv/issues/16007) open, [PR #22533](https://github.com/astral-sh/uv/pull/22533) open, has conflicts |
| pre-commit 4.7.0, hooks from a git repository | `mismatched algorithms: client sha1; server sha256` | [#3434](https://github.com/pre-commit/pre-commit/issues/3434) closed, will not be changed |
| Composer 2.11.4, a git repository, by tag | `could not be resolved` | for SHA-256: [PR #13370](https://github.com/composer/composer/pull/13370) open; for Git 3.0: [#13459](https://github.com/composer/composer/issues/13459) |
| Cargo 1.100.1 | `unknown remote object format 'sha256'` | [#14942](https://github.com/rust-lang/cargo/issues/14942) open, [PR #16939](https://github.com/rust-lang/cargo/pull/16939) open |
| Yarn 1.22.22 | `Couldn't find match for` | none found; Yarn 1 is frozen |
| Yarn 4.19.0 | `Unknown tag` | none found |
| pnpm 12.30.0 | `Invalid git commit hash` | [PR #19179](https://github.com/pnpm/pnpm/pull/19179) merged, fixed in 12.30.1 |
| `git submodule add` of a SHA-256 repository in a SHA-1 project | `cannot add a submodule of a different hash algorithm` | by design |
<!-- /new -->

These install it: npm, pnpm 12.30.1, Bun, pip, Poetry, Go and Bundler. Composer works with a branch instead of a tag. pre-commit works when you have the 3.0 preview; uv then fails with another message.

I also looked for cut commit ids in lock files and found none. Where a tool wrote a lock file, a second install from it gave the same commit, also after the tag had moved, or stopped.

## Working inside a SHA-256 repository
A plain `git init` of 3.0 changes two formats: the hash, and the way branches are stored ([reftable](https://git-scm.com/docs/reftable)). Several tools can read the first and not the second. "Nothing" means that the tool gave no error.

<!-- inside -->
| tool | in a SHA-256 repository | in one made by 3.0 | upstream |
|---|---|---|---|
| `cargo package` with uncommitted changes | nothing, and packs them | nothing, and packs them | [#14942](https://github.com/rust-lang/cargo/issues/14942) open, [PR #17963](https://github.com/rust-lang/cargo/pull/17963) open |
| `cargo package`, the commit it records | nothing, and leaves it out | nothing, and leaves it out | the same |
| lazygit 0.68.0, files of the first commit | nothing, the list is empty | nothing, the list is empty | [PR #5434](https://github.com/jesseduffield/lazygit/pull/5434) and [#5505](https://github.com/jesseduffield/lazygit/pull/5505) open |
| delta 0.25.0, a changed submodule | nothing, and drops the old commit | not run | [PR #2476](https://github.com/dandavison/delta/pull/2476) open |
| tig 2.6.1, the commit id in the status bar | nothing, and cuts it to 40 characters | nothing, and cuts it to 40 characters | [PR #1302](https://github.com/jonas/tig/pull/1302) open since 2023 |
| tig 2.6.1, `tig status` | `Failed to load status data` | `Failed to load status data` | the same |
| tig 2.6.1, `tig blame` | `No blame exist` | `No blame exist` | the same |
| gitui 0.28.1 | `unknown object format 'sha256'` | `unsupported extension name extensions.refstorage` | SHA-256: [#3001](https://github.com/gitui-org/gitui/pull/3001) merged, not released; reftable: [#2700](https://github.com/gitui-org/gitui/issues/2700) open |
| git-filter-repo 2.47.0 | `invalid literal for int()` | `invalid literal for int()` | [#559](https://github.com/newren/git-filter-repo/issues/559) and [PR #736](https://github.com/newren/git-filter-repo/pull/736) open |
| pre-commit 4.7.0 as a pre-push hook, `git push --delete` | `Invalid revision range` | `Invalid revision range` | [#3664](https://github.com/pre-commit/pre-commit/issues/3664) open |
| git 2.34.1, the version of Ubuntu 22.04 | works | `unknown repository extension found: refstorage` | by design, reftable needs Git 2.45 |
| git 2.43.0, the version of Ubuntu 24.04 | works | `unknown repository extension found: refstorage` | by design, reftable needs Git 2.45 |
| git 2.43.0, `git submodule add` in a SHA-1 project | `does not have a commit checked out` | not run | by design |
| jj 0.48.0 | works | `unsupported storage backend, such as reftable` | reftable: [#9358](https://github.com/jj-vcs/jj/issues/9358) open |
| gitoxide 0.62.0 | works | `unsupported storage backend, such as reftable` | reftable: [#2965](https://github.com/GitoxideLabs/gitoxide/pull/2965) closed without a merge |
| starship 1.28.1, the prompt on a detached head | works | nothing, and leaves the commit out | none found for this; [#6086](https://github.com/starship/starship/issues/6086) on reftable is closed as done |
| Git LFS 3.8.1, push to a bare repository in a local folder | works | `cannot use bare repository` | none found |
<!-- /inside -->

With `init.defaultRefFormat=files`, the preview made a repository with the old way of storing branches, and with both lines one like today's. I checked the format, and did not run each tool on it again.

No trouble: git 2.98 itself, gh, gitleaks, `go build`, setuptools-scm, semantic-release, oh-my-posh, and staging and committing in lazygit. gh is nearly untested: only one command works without a network.

## How I tried it
Each tool did a normal job in a closed box: install a git dependency, install again from the lock file, run a hook, look at a log. The result was checked, not only the exit code. The same job ran with a SHA-1 repository first; where that failed, the row does not count (one did: Poetry after a force push).

70 rows, 329 cells, 987 runs: three for each cell, and the three always agreed. [Every cell and every message](results/all-rows.md). The [runs](results/runs.jsonl) leave out the commands that prepare the test and the times; [one row as it was recorded](results/example-uv-install-raw.jsonl), only with the home folder of the box written as `~`.

**Try your own tool:** `GIT_DEFAULT_HASH=sha256` in front of a command makes today's git create SHA-256 repositories for that command only. Use an empty cache.

## Who had parts of this before
- [stackness.dev](https://stackness.dev/blog/git-sha-256-repository-compatibility-test-your-stack-before-git-3-0-makes-it-the-default), 7 October 2026, described the failing `git fetch` after `git init` and the setting against it, and has a good table of git libraries such as libgit2, go-git and JGit, with Git LFS and git-filter-repo.
- [Scott Chacon](https://blog.gitbutler.com/git-3-sha-256) showed the push error and argues against the new default.
- I found no table for everyday tools, so I made one. Most single failures in it were reported by somebody before; the links are in the tables. "None found" means a few searches, not proof.
- GitHub has offered SHA-256 repositories as a public preview since 3 December 2026.

## Limits
- One version of each tool, one Linux machine, small repositories. For github.com and gitlab.com some tools use an API or an archive instead of git. I did not test that.
- The old gits are built from the released source, without the changes that Ubuntu makes. Cargo is the build of Arch Linux. semantic-release was 25.0.9, not the newest.
- For ten minutes another measurement ran on the machine at the same time. 180 of the runs fall into them, mostly Composer, pnpm 12.30.1, Bundler and pip. No time was measured, and the three runs of each cell agree.
- I corrected the rule that tells a clear message from a confusing one after a first pass, and ran all rows again.
- The [guesses](predictions/PREDICTIONS.md) were [locked](predictions/LOCKED.sha256) before the first run. Many were wrong: I expected errors from npm, Poetry and jj, and from Go, pnpm and Yarn 4 under the new default, and they work. I did not foresee the trouble with reftable and bare repositories at all.
- An AI wrote the harness and ran it.

The tables come from the runs: `python3 -I experiments/2026-12-24-git-3/harness/table.py`.
