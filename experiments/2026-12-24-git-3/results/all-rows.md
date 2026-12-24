# Every row and every cell
Made by `harness/table.py` from [runs.jsonl](runs.jsonl). Each cell is three runs with the same outcome.
`NO LOCK`: nothing was installed, so there was no lock file to look at. `void`: it does not work with SHA-1 either. `CLEAR ERROR`: the message names the hash or the format.

## The repository is a dependency or a remote

| row | tool | SHA-1 (control) | SHA-256 | SHA-1, today's git set to SHA-256 | SHA-1, the user has 3.0 | the same with `init.defaultObjectFormat=sha1` | SHA-256, the user has 3.0 |
|---|---|---|---|---|---|---|---|
| `bun.install` | Bun 1.5.0 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `bun.lock` | Bun 1.5.0 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `bundler.install` | Bundler 4.1.4 (Ruby 3.4.13) | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `bundler.lock` | Bundler 4.1.4 (Ruby 3.4.13) | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `cargo-cli.install` | Cargo, git-fetch-with-cli 1.100.1 | WORKS | CLEAR ERROR | WORKS | WORKS | WORKS | CLEAR ERROR |
| `cargo-cli.lock` | Cargo, git-fetch-with-cli 1.100.1 | WORKS | NO LOCK | WORKS | WORKS | WORKS | NO LOCK |
| `cargo.install` | Cargo 1.100.1 (Arch build, system libgit2 1.9.8) | WORKS | CLEAR ERROR | WORKS | WORKS | WORKS | CLEAR ERROR |
| `cargo.lock` | Cargo 1.100.1 (Arch build, system libgit2 1.9.8) | WORKS | NO LOCK | WORKS | WORKS | WORKS | NO LOCK |
| `composer.branch` | Composer 2.11.4 | WORKS | WORKS | WORKS | CONFUSING ERROR | CONFUSING ERROR | CONFUSING ERROR |
| `composer.install` | Composer 2.11.4 | WORKS | CONFUSING ERROR | WORKS | CONFUSING ERROR | CONFUSING ERROR | CONFUSING ERROR |
| `composer.lock` | Composer 2.11.4 | WORKS | NO LOCK | WORKS | NO LOCK | NO LOCK | NO LOCK |
| `git.clone` | git 2.98.0 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `git.firstpush` | git 2.98.0 | WORKS | CLEAR ERROR | CLEAR ERROR | CLEAR ERROR | WORKS | WORKS |
| `git.initfetch` | git 2.98.0 | WORKS | CLEAR ERROR | CLEAR ERROR | CLEAR ERROR | WORKS | WORKS |
| `git.submodule` | git 2.98.0 | WORKS | CLEAR ERROR | WORKS | WORKS | WORKS | CLEAR ERROR |
| `gix.clone` | gitoxide 0.62.0 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `go.commit` | Go 1.27.5 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `go.install` | Go 1.27.5 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `go.lock` | Go 1.27.5 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `jj.clone` | jj 0.48.0 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `npm.install` | npm 12.2.3 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `npm.lock` | npm 12.2.3 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pip.commit` | pip 26.3.1 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pip.gone` | pip 26.3.1 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pip.install` | pip 26.3.1 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pip.lock` | pip 26.3.1 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pnpm-12.30.1.install` | pnpm (newest) 12.30.1 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pnpm-12.30.1.lock` | pnpm (newest) 12.30.1 | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pnpm.install` | pnpm 12.30.0 | WORKS | CLEAR ERROR | WORKS | WORKS | WORKS | CLEAR ERROR |
| `pnpm.lock` | pnpm 12.30.0 | WORKS | NO LOCK | WORKS | WORKS | WORKS | NO LOCK |
| `poetry.gone` | Poetry 2.5.3 (Dulwich 1.2.22) | CONFUSING ERROR | void | void | void | void | void |
| `poetry.install` | Poetry 2.5.3 (Dulwich 1.2.22) | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `poetry.lock` | Poetry 2.5.3 (Dulwich 1.2.22) | WORKS | WORKS | WORKS | WORKS | WORKS | WORKS |
| `pre-commit.hookrepo` | pre-commit 4.7.0 | WORKS | CLEAR ERROR | CLEAR ERROR | CLEAR ERROR | WORKS | WORKS |
| `uv.install` | uv 0.14.0 | WORKS | CLEAR ERROR | CLEAR ERROR | CLEAR ERROR | WORKS | CLEAR ERROR |
| `uv.lock` | uv 0.14.0 | WORKS | NO LOCK | NO LOCK | NO LOCK | WORKS | NO LOCK |
| `yarn1.install` | Yarn 1 1.22.22 | WORKS | CONFUSING ERROR | WORKS | WORKS | WORKS | CONFUSING ERROR |
| `yarn1.lock` | Yarn 1 1.22.22 | WORKS | NO LOCK | WORKS | WORKS | WORKS | NO LOCK |
| `yarn4.install` | Yarn 4 4.19.0 | WORKS | CONFUSING ERROR | WORKS | WORKS | WORKS | CONFUSING ERROR |
| `yarn4.lock` | Yarn 4 4.19.0 | WORKS | NO LOCK | WORKS | WORKS | WORKS | NO LOCK |

## The tool is used inside the repository

| row | tool | SHA-1 (control) | SHA-256 | made by a plain `git init` of 3.0 |
|---|---|---|---|---|
| `cargo.package` | Cargo 1.100.1 (Arch build, system libgit2 1.9.8) | WORKS | SILENTLY WRONG | SILENTLY WRONG |
| `cargo.package-dirty` | Cargo 1.100.1 (Arch build, system libgit2 1.9.8) | WORKS | SILENTLY WRONG | SILENTLY WRONG |
| `delta.diff` | delta 0.25.0 | WORKS | WORKS | WORKS |
| `delta.submodule` | delta 0.25.0 | WORKS | SILENTLY WRONG | not run |
| `gh.default-repo` | gh 2.108.0 | WORKS | WORKS | WORKS |
| `git-filter-repo.path` | git-filter-repo 2.47.0 | WORKS | CRASH | CRASH |
| `git-lfs.roundtrip` | Git LFS 3.8.1 | WORKS | WORKS | CONFUSING ERROR |
| `git.2.34` | git 2.34.1 (Ubuntu 22.04) 2.34.1 | WORKS | WORKS | CONFUSING ERROR |
| `git.2.43` | git 2.43.0 (Ubuntu 24.04) 2.43.0 | WORKS | WORKS | CONFUSING ERROR |
| `git.look` | git 2.98.0 | WORKS | WORKS | WORKS |
| `git.pin` | git 3.0 preview 2.98.0 built with WITH_BREAKING_CHANGES | WORKS | not run | not run |
| `git.submodule-old` | git 2.43.0 (Ubuntu 24.04) 2.43.0 | WORKS | CONFUSING ERROR | not run |
| `git.worktree-bundle` | git 2.98.0 | WORKS | WORKS | WORKS |
| `gitleaks.scan` | gitleaks 8.30.1 | WORKS | WORKS | WORKS |
| `gitui.look` | gitui 0.28.1 | WORKS | CLEAR ERROR | CONFUSING ERROR |
| `gix.look` | gitoxide 0.62.0 | WORKS | WORKS | CONFUSING ERROR |
| `go.stamp` | Go 1.27.5 | WORKS | WORKS | WORKS |
| `jj.open` | jj 0.48.0 | WORKS | WORKS | CONFUSING ERROR |
| `lazygit.commit` | lazygit 0.68.0 | WORKS | WORKS | WORKS |
| `lazygit.first-commit` | lazygit 0.68.0 | WORKS | SILENTLY WRONG | SILENTLY WRONG |
| `lazygit.look` | lazygit 0.68.0 | WORKS | WORKS | WORKS |
| `oh-my-posh.prompt` | oh-my-posh 33.4.4 | WORKS | WORKS | WORKS |
| `pre-commit.push-delete` | pre-commit 4.7.0 | WORKS | CONFUSING ERROR | CONFUSING ERROR |
| `semantic-release.dry` | semantic-release 25.0.9 | WORKS | WORKS | WORKS |
| `setuptools-scm.version` | setuptools-scm 10.3.4 | WORKS | WORKS | WORKS |
| `starship.prompt` | starship 1.28.1 | WORKS | WORKS | SILENTLY WRONG |
| `tig.blame` | tig 2.6.1 | WORKS | CONFUSING ERROR | CONFUSING ERROR |
| `tig.look` | tig 2.6.1 | WORKS | SILENTLY WRONG | SILENTLY WRONG |
| `tig.status` | tig 2.6.1 | WORKS | CONFUSING ERROR | CONFUSING ERROR |

## With `safe.bareRepository` set by hand

- `composer.bare`, SHA-1 (control): WORKS
- `composer.bare`, SHA-1, today's git, bareRepository=explicit: CONFUSING ERROR
- `composer.bare`, SHA-1, the user has 3.0: CONFUSING ERROR
- `composer.bare`, SHA-1, 3.0, bareRepository=explicit written out: CONFUSING ERROR
- `composer.bare`, SHA-1, 3.0, bareRepository=all: WORKS
- `git-lfs.roundtrip`, made by 3.0, bareRepository=all: WORKS

## What was printed

`$W` is the folder of the run, `~` its home folder, `$R` the folder of the tools. Cut at 600 characters.
- `cargo-cli.install`, CLEAR ERROR, SHA-256; SHA-256, the user has 3.0
  > error: failed to get `dep` as a dependency of package `app v0.1.0 ($W/app)` / failed to load source for dependency `dep` / failed to clone into: ~/.cargo/git/db/dep-dd1610322123e7d9 / `git fetch` failed for http://127.0.0.1:8080/dep.git
- `cargo.install`, CLEAR ERROR, SHA-256; SHA-256, the user has 3.0
  > error: failed to get `dep` as a dependency of package `app v0.1.0 ($W/app)` / failed to load source for dependency `dep` / failed to clone into: ~/.cargo/git/db/dep-dd1610322123e7d9 / unknown remote object format 'sha256'; class=Invalid (3)
- `cargo.package`, SILENTLY WRONG, SHA-256; made by a plain `git init` of 3.0
  > the crate records the commit: no .cargo_vcs_info.json in the crate, and no message about it
- `cargo.package-dirty`, SILENTLY WRONG, SHA-256; made by a plain `git init` of 3.0
  > uncommitted changes are refused: exit 0, packaged without a word about the uncommitted file: ps://doc.rust-lang.org/cargo/reference/manifest.html#package-metadata for more info Packaging dep v1.0.0 ($W/src) Packaged 13 files, 2.4KiB (1.6KiB compressed)
- `composer.bare`, CONFUSING ERROR, SHA-1, today's git, bareRepository=explicit
  > Executing command (~/.composer/cache/vcs/http---127.0.0.1-8080-dep.git/): 'git' 'remote' '-v' Executing command (~/.composer/cache/vcs/http---127.0.0.1-8080-dep.git/): 'git' 'remote' 'set-url' 'origin' '--' 'http://127.0.0.1:8080/dep.git' Executing command (CWD): 'git' '--version' // Failed to execute git remote set-url origin -- http://127.0.0.1:8080/dep.gi t fatal: cannot use bare repository '~/.com poser/cache/vcs/http---127.0.0.1-8080-dep.git' (safe.bareRepository is 'exp licit') Exception trace: at phar:///usr/bin/composer/src/Composer/Util/Git.php:718 Composer\Util\Git->throwException() at
- `composer.bare`, CONFUSING ERROR, SHA-1, the user has 3.0
  > Executing command (~/.composer/cache/vcs/http---127.0.0.1-8080-dep.git/): 'git' 'remote' '-v' Executing command (~/.composer/cache/vcs/http---127.0.0.1-8080-dep.git/): 'git' 'remote' 'set-url' 'origin' '--' 'http://127.0.0.1:8080/dep.git' Executing command (CWD): 'git' '--version' // Failed to execute git remote set-url origin -- http://127.0.0.1:8080/dep.gi t fatal: cannot use bare repository '~/.compos er/cache/vcs/http---127.0.0.1-8080-dep.git' (safe.bareRepository is 'explic it') Exception trace: at phar:///usr/bin/composer/src/Composer/Util/Git.php:718 Composer\Util\Git->throwException() at ph
- `composer.bare`, CONFUSING ERROR, SHA-1, 3.0, bareRepository=explicit written out
  > Executing command (~/.composer/cache/vcs/http---127.0.0.1-8080-dep.git/): 'git' 'remote' '-v' Executing command (~/.composer/cache/vcs/http---127.0.0.1-8080-dep.git/): 'git' 'remote' 'set-url' 'origin' '--' 'http://127.0.0.1:8080/dep.git' Executing command (CWD): 'git' '--version' // Failed to execute git remote set-url origin -- http://127.0.0.1:8080/dep.gi t fatal: cannot use bare repository '~/.co mposer/cache/vcs/http---127.0.0.1-8080-dep.git' (safe.bareRepository is 'ex plicit') Exception trace: at phar:///usr/bin/composer/src/Composer/Util/Git.php:718 Composer\Util\Git->throwException() a
- `composer.branch`, CONFUSING ERROR, SHA-1, the user has 3.0
  > Composer could not detect the root package (acme/app) version, defaulting to '1.0.0'. See https://getcomposer.org/root-version / Failed to execute git remote set-url origin -- http://127.0.0.1:8080/dep.gi / fatal: cannot use bare repository '~/.comp
- `composer.branch`, CONFUSING ERROR, the same with `init.defaultObjectFormat=sha1`; SHA-256, the user has 3.0
  > Composer could not detect the root package (acme/app) version, defaulting to '1.0.0'. See https://getcomposer.org/root-version / Failed to execute git remote set-url origin -- http://127.0.0.1:8080/dep.gi / fatal: cannot use bare repository '~/.c
- `composer.install`, CONFUSING ERROR, SHA-256
  > Composer could not detect the root package (acme/app) version, defaulting to '1.0.0'. See https://getcomposer.org/root-version / Your requirements could not be resolved to an installable set of packages.
- `composer.install`, CONFUSING ERROR, SHA-1, the user has 3.0
  > Composer could not detect the root package (acme/app) version, defaulting to '1.0.0'. See https://getcomposer.org/root-version / Failed to execute git remote set-url origin -- http://127.0.0.1:8080/dep.gi / fatal: cannot use bare repository '~/.com
- `composer.install`, CONFUSING ERROR, the same with `init.defaultObjectFormat=sha1`; SHA-256, the user has 3.0
  > Composer could not detect the root package (acme/app) version, defaulting to '1.0.0'. See https://getcomposer.org/root-version / Failed to execute git remote set-url origin -- http://127.0.0.1:8080/dep.gi / fatal: cannot use bare repository '~/.
- `delta.submodule`, SILENTLY WRONG, SHA-256
  > old and new commit are shown: sub ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────── ───┐ 1: │ ───┘ Subproject commit cadfc7897f609b62addd476b468ed21d5524ca69227b063e99709bfad70edfc9 | in delta's short form: sub ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────── ───┐ 1: │ ───┘ Subproject commit cadfc7897f609b62addd476b468ed21d5524ca69227b063e99709bfad70edfc9
- `git-filter-repo.path`, CRASH, SHA-256; made by a plain `git init` of 3.0
  > ValueError: invalid literal for int() with base 10: b'a66eed3ef94811655d8bbdab37bc5d3d8830d960dd66c8dcaba5193d328d1b53' / fatal: stream ends early
- `git-lfs.roundtrip`, CONFUSING ERROR, made by a plain `git init` of 3.0
  > error initializing custom adapter "lfs-standalone-file" worker 0: [0] error creating handler: failed to call `git rev-parse --git-dir`: fatal: cannot use bare repository '$W/remote.git' (safe.bareRepository is 'explicit') / error: failed to push some refs to 'file://$W/remote.git'
- `git.2.34`, CONFUSING ERROR, made by a plain `git init` of 3.0
  > fatal: unknown repository extension found: refstorage
- `git.2.43`, CONFUSING ERROR, made by a plain `git init` of 3.0
  > fatal: unknown repository extension found: refstorage
- `git.firstpush`, CLEAR ERROR, SHA-256; SHA-1, today's git set to SHA-256; SHA-1, the user has 3.0
  > fatal: the receiving end does not support this repository's hash algorithm / fatal: the remote end hung up unexpectedly
- `git.initfetch`, CLEAR ERROR, SHA-256
  > fatal: mismatched algorithms: client sha1; server sha256
- `git.initfetch`, CLEAR ERROR, SHA-1, today's git set to SHA-256; SHA-1, the user has 3.0
  > fatal: mismatched algorithms: client sha256; server sha1
- `git.submodule`, CLEAR ERROR, SHA-256; SHA-256, the user has 3.0
  > error: cannot add a submodule of a different hash algorithm / error: unable to index file 'sub/' / fatal: adding files failed / fatal: Failed to add submodule 'sub'
- `git.submodule-old`, CONFUSING ERROR, SHA-256
  > error: 'sub/' does not have a commit checked out / fatal: adding files failed / fatal: Failed to add submodule 'sub'
- `gitui.look`, CLEAR ERROR, SHA-256
  > Error: invalid repo path: unknown object format 'sha256'; class=Repository (6); code=Invalid (-21)
- `gitui.look`, CONFUSING ERROR, made by a plain `git init` of 3.0
  > Error: invalid repo path: unsupported extension name extensions.refstorage; class=Repository (6)
- `gix.look`, CONFUSING ERROR, made by a plain `git init` of 3.0
  > Error: The reference at "HEAD" could not be decoded, at gix-ref/src/store/file/find.rs:298 / 0: Could not decode reference, input="ref: refs/heads/.invalid\n", at gix-ref/src/store/file/loose/reference/decode.rs:59 / 1: This reference uses an unsupported storage backend, such as reftable, at gix-ref/src/store/file/loose/reference/decode.rs:27
- `jj.open`, CONFUSING ERROR, made by a plain `git init` of 3.0
  > Error: Failed to open git repository / 1: The reference at "HEAD" could not be decoded / 2: Could not decode reference, input="ref: refs/heads/.invalid\n" / 3: This reference uses an unsupported storage backend, such as reftable
- `lazygit.first-commit`, SILENTLY WRONG, SHA-256; made by a plain `git init` of 3.0
  > files of the first commit: missing on screen: ['A MARK']
- `pnpm.install`, CLEAR ERROR, SHA-256; SHA-256, the user has 3.0
  > Error: × installing dependencies / ╰─▶ Failed to resolve dependency tree: Failed to resolve dependency: Invalid git commit hash "cadfc7897f609b62addd476b468ed21d5524ca69227b063e99709bfad70edfc9" for repository "http://127.0.0.1:8080/dep.git". Expected a 40-character hexadecimal SHA. / Failed to resolve dep@git+http://127.0.0.1:8080/dep.git#v1.0.0
- `poetry.gone`, CONFUSING ERROR, SHA-1 (control); SHA-1, today's git set to SHA-256; SHA-1, the user has 3.0; the same with `init.defaultObjectFormat=sha1`
  > | Failed to clone http://127.0.0.1:8080/dep.git at '716074199d3aabe76be202c3a1f90ae16bcdec1b', verify ref exists on remote. / | Note: This error arises from interacting with the specified vcs source and is likely not a Poetry issue. / | - is invalid (must be a sha or symref)
- `poetry.gone`, CONFUSING ERROR, SHA-256; SHA-256, the user has 3.0
  > | Failed to clone http://127.0.0.1:8080/dep.git at '45267cfc9e646446cfb329ad2b5aa0362a1dbf046a92e054a9cd25a2367fe954', verify ref exists on remote. / | Note: This error arises from interacting with the specified vcs source and is likely not a Poetry issue. / | - is invalid (must be a sha or symref)
- `pre-commit.hookrepo`, CLEAR ERROR, SHA-256
  > An unexpected error has occurred: CalledProcessError: command: ('/usr/bin/git', 'fetch', 'origin', '--tags') / fatal: mismatched algorithms: client sha1; server sha256
- `pre-commit.hookrepo`, CLEAR ERROR, SHA-1, today's git set to SHA-256
  > An unexpected error has occurred: CalledProcessError: command: ('/usr/bin/git', 'fetch', 'origin', '--tags') / fatal: mismatched algorithms: client sha256; server sha1
- `pre-commit.hookrepo`, CLEAR ERROR, SHA-1, the user has 3.0
  > An unexpected error has occurred: CalledProcessError: command: ('$R/bin/git-3preview/bin/git', 'fetch', 'origin', '--tags') / fatal: mismatched algorithms: client sha256; server sha1
- `pre-commit.push-delete`, CONFUSING ERROR, SHA-256
  > An unexpected error has occurred: CalledProcessError: command: ('/usr/lib/git-core/git', 'diff', '--name-only', '--no-ext-diff', '-z', 'd6a9a0464955864efd0f6064297fa0de8b25cd8828e497463a61b00ff2606523..0000000000000000000000000000000000000000000000000000000000000000') / fatal: Invalid revision range d6a9a0464955864efd0f6064297fa0de8b25cd8828e497463a61b00ff2606523..0000000000000000000000000000000000000000000000000000000000000000 / error: failed to push some refs to '$W/remote.git'
- `pre-commit.push-delete`, CONFUSING ERROR, made by a plain `git init` of 3.0
  > An unexpected error has occurred: CalledProcessError: command: ('$R/bin/git-3preview/libexec/git-core/git', 'diff', '--name-only', '--no-ext-diff', '-z', 'd6a9a0464955864efd0f6064297fa0de8b25cd8828e497463a61b00ff2606523..0000000000000000000000000000000000000000000000000000000000000000') / fatal: Invalid revision range d6a9a0464955864efd0f6064297fa0de8b25cd8828e497463a61b00ff2606523..0000000000000000000000000000000000000000000000000000000000000000 / error: failed to push some refs to '$W/remote.git'
- `starship.prompt`, SILENTLY WRONG, made by a plain `git init` of 3.0
  > commit: on  main ||[!] | default configuration, detached head: shows the commit: src on  HEAD is 📦 v1.0.0 via 🐹 v1.27.5 via  v24.24.0 via 🐘 v8.5.14 via 🐍 v3.14.10 via 🦀 v1.100.1 ❯
- `tig.blame`, CONFUSING ERROR, SHA-256; made by a plain `git init` of 3.0
  > =[blame] dep.go ...0%>tig: No blame exist for dep.go
- `tig.look`, SILENTLY WRONG, SHA-256; made by a plain `git init` of 3.0
  > the status bar shows the full commit id: shown cb6bb6c421298ce4ef20e5e75774f3e9b573ffce, commit is cb6bb6c421298ce4ef20e5e75774f3e9b573ffce8d7ddf22d65e5162d23fbe99
- `tig.status`, CONFUSING ERROR, SHA-256; made by a plain `git init` of 3.0
  > =>tig: Failed to load status data
- `uv.install`, CLEAR ERROR, SHA-256
  > cause: Git operation failed / cause: failed to clone into: ~/.cache/uv/git-v2/db/6cd6141b31b4088f / cause: failed to fetch tag `v1.0.0` / fatal: mismatched algorithms: client sha1; server sha256
- `uv.install`, CLEAR ERROR, SHA-1, today's git set to SHA-256; SHA-1, the user has 3.0
  > cause: Git operation failed / cause: failed to clone into: ~/.cache/uv/git-v2/db/6cd6141b31b4088f / cause: failed to fetch tag `v1.0.0` / fatal: mismatched algorithms: client sha256; server sha1
- `uv.install`, CLEAR ERROR, SHA-256, the user has 3.0
  > error: Failed to download and build `dep @ git+http://127.0.0.1:8080/dep.git@v1.0.0` / cause: Git operation failed / cause: failed to find tag `v1.0.0` / cause: Object ID must be exactly 40 hex characters
- `yarn1.install`, CONFUSING ERROR, SHA-256; SHA-256, the user has 3.0
  > error Couldn't find match for "cadfc7897f609b62addd476b468ed21d5524ca69227b063e99709bfad70edfc9" in "refs/heads/main,refs/heads/other,refs/tags/v1.0.0" for "http://127.0.0.1:8080/dep.git".
- `yarn4.install`, CONFUSING ERROR, SHA-256; SHA-256, the user has 3.0
  > ➤ YN0001: │ Error: dep@http://127.0.0.1:8080/dep.git#tag=v1.0.0: Unknown tag ("v1.0.0") / ➤ YN0000: · Failed with errors in 0s
