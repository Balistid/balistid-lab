# `couldn't find remote ref`, although the commit exists: CI and Git 3.0's new default

## In short
Does your job stop with `fatal: couldn't find remote ref <a commit that exists>` or `mismatched algorithms: client sha256; server sha1`? Then its git probably created a SHA-256 repository, and yours is an ordinary SHA-1 one. Git 3.0 will do that by default. If the id in the message has 64 characters, it is the other way round: the repository is SHA-256, and this page does not help. For `actions/checkout`, take v6.0.3 or later.

**Repair it** in GitHub Actions, for the whole workflow or one job:

```
env:
  GIT_DEFAULT_HASH: sha1
```

**Test your CI today**, without Git 3.0, on a branch that does not deploy: the same line with `sha256`. A pass is not proof, some tools do not hand the variable to git.

Nothing breaks before the new default reaches the machine that runs git. `git clone` works, a plain `git init` followed by `git fetch` does not.

I ran four CI tools whole with the new default. All four failed on an ordinary repository, and for BuildKit and Dagger neither the variable nor `git config` helped:

<img src="results/whole-tools.svg" width="560" alt="Fetching an ordinary repository with SHA-256 as the default. actions/checkout fails, and works with the variable set to sha1. Jenkins fails, and works with the variable or with git config set to sha1. BuildKit and Dagger fail in all three cases.">

**For the other CI systems and build tools I ran only their git commands, not the tools themselves.** In 21 projects of 29 they failed: [the table](#the-git-commands-of-29-projects). [npm and pnpm](#npm-and-pnpm) fail with some git dependencies. Uv, pre-commit, Composer and other tools on your own machine: [everyday tools](everyday-tools.md).

## Four CI tools, run whole
On GitHub's `ubuntu-latest`, 24 December 2026, with the repository of this lab or octocat/Hello-World. [What the jobs printed](results/whole-tools.txt), the runs [1](https://github.com/Balistid/balistid-lab/actions/runs/51589763321), [2](https://github.com/Balistid/balistid-lab/actions/runs/51593092384), [3](https://github.com/Balistid/balistid-lab/actions/runs/51593092404), [4](https://github.com/Balistid/balistid-lab/actions/runs/51604066887), and [what I had guessed](predictions/CI.md).

**actions/checkout** ([workflow](whole-tools/checkout.yml), Git 2.56.1). v4.4.0, v6.1.0 and v7.0.1 failed after three tries, two runs each. With `fetch-depth: 0` the message names the two algorithms. In the default it says only `couldn't find remote ref`, because the action asks for one commit by its id. v6 and v7 look up the format of the repository, but pass it to `git init` only when it is SHA-256. With the variable set to `sha1` it worked.

A folder left by a failed job does no harm in the default: the action made it again. With `clean: false` the next job failed too. Then the folder has to go, and with it the files that `clean: false` was there to keep, so save those first.

**Jenkins** 2.580.3 with git plugin 5.11.1 ([script](whole-tools/jenkins.sh), Git 2.47.3). One job failed with `mismatched algorithms`. It worked with `GIT_DEFAULT_HASH=sha1` in the environment of Jenkins, and with `git config --global init.defaultObjectFormat sha1`.

**BuildKit** v0.35.2 ([script](whole-tools/buildkit.sh), Git 2.54.1), once with `ADD <git address>` in a Dockerfile and once with a git address as the build context. Both failed with `mismatched algorithms`. None of these helped: the variable at the client, the variable in the container of the daemon, `git config` in that container. BuildKit starts git with an empty environment of its own. It worked when a small `git` script inside the image set the variable. [Reported](https://github.com/moby/buildkit/issues/7601).

**Dagger** v1.0.0 ([script](whole-tools/dagger.sh), Git 2.56.1) had to list the files of a repository. It failed with `couldn't find remote ref`. As with BuildKit, none of these helped: the variable at the client, the variable in the container of the engine, `git config` in that container. It worked when the script inside the image set the variable.

For Jenkins, BuildKit and Dagger a [small script](whole-tools/git-new-default.sh) in front of git changes the default. Like the real one, it gives way to the variable and to `git config`.

## npm and pnpm
Both can install a dependency straight from GitHub. I ran them whole ([script](whole-tools/git-dependencies.sh), [output](results/git-dependencies.txt)) with npm/ini, once as it is and once as if it were private: the tool got a 404 from github.com and codeload.github.com, and only git reached the repository. Today's git, default set to SHA-256 with `GIT_DEFAULT_HASH=sha256`:

| dependency on GitHub | result |
|---|---|
| pnpm 12.30.1 and 11.29.1, public repository, a commit | works, it downloads an archive and does not use git to fetch |
| pnpm 12.30.1 and 11.29.1, **private** repository, a commit | **fails**, `couldn't find remote ref <commit>` |
| npm 12.2.3, a **pull request** (`git+https://github.com/…#refs/pull/332/head`), public or private | **fails**, `git@github.com: Permission denied (publickey)` |
| npm 12.2.3, private repository, a branch, a tag, or an older commit | works, it uses `git clone` |

npm's message misleads: its fetch fails, then it tries again over SSH, and you see only the error of the second try. With an SSH key for GitHub you may see another one. With today's default everything worked, and so did the new default with `GIT_DEFAULT_HASH=sha1`. Yarn and Bun I did not try this way.

## The git commands of 29 projects
I copied them from the source of each project and ran them with a preview of Git 3.0: 29 projects, 35 sequences of commands. 4 of these 29 I also ran whole, see above; for the other 25 only the commands. A tool could still have a way out that I missed.

In 21 projects they failed on an ordinary SHA-1 repository. Three of those hardly count: Argo CD, Meson and go-getter.

**A** is `mismatched algorithms: client sha256; server sha1`, **B** is `couldn't find remote ref <commit>`, **C** is `Remote revision <commit> not found in upstream origin`. "No help" means that the setting did not reach git. Set it where git runs, so inside the container.

<!-- replay -->
| project | which commands | error | `GIT_DEFAULT_HASH=sha1` | `git config` line | reported before |
|---|---|---|---|---|---|
| actions/checkout | v7.0.1, the default | **B** | helps | helps | [a user warned of it](https://github.com/actions/checkout/issues/1843#issuecomment-7938851925) on 22 Dec |
|  | `fetch-depth: 0` | **A** | helps | helps |  |
| GitLab Runner | the default | **B** | helps | helps | none found |
|  | `FF_USE_GIT_NATIVE_CLONE`, off by default | **C** | helps | helps |  |
| Jenkins, command-line git |  | **A** | helps | helps | other direction: [#1687](https://github.com/jenkinsci/git-client-plugin/issues/1687) |
| BuildKit (clears the environment of git) | `docker build` with a git address, `ADD <git address>` | **A** | **no help** | **no help** | none found, so [I reported it](https://github.com/moby/buildkit/issues/7601) |
| Docker's classic builder (replaces `HOME`) | the copy in the daemon, used over its API; by its source `docker build` at the command line keeps `HOME`, so there both should help | **A** | helps | **no help** | none found |
| Azure Pipelines agent |  | **B** | helps | helps | none found |
| Tekton git-clone | by its source a user can hand in the `git config` line only as the `.gitconfig` of the credentials | **A** | helps | helps | none found |
| Drone |  | **A** | helps | helps | none found |
| Dagger (clears the environment of git) |  | **B** | **no help** | **no help** | none found |
| Prow (a job cannot pass the variable to clonerefs, it must be in the image) | clonerefs | **A** | helps | helps | other direction: [#1106](https://github.com/kubernetes-sigs/prow/issues/1106) |
| nixpkgs (replaces `HOME`) | `nix-prefetch-git` started by hand; by its source a build with `fetchgit` runs the same script and does not pass the variable on | **B** | helps | **no help** | [#589545](https://github.com/NixOS/nixpkgs/issues/589545), in their own tracker |
| Bazel (9.4.0 works) | up to 9.3.3 | **B** | helps | helps | repaired in 9.4.0, [#33139](https://github.com/bazelbuild/bazel/pull/33139) |
| Podman build (Buildah) |  | **A** | helps | helps | none found |
| Kustomize | remote bases | **A** | helps | helps | none found |
| vcpkg | git registries | **A** | helps | helps | [#2198](https://github.com/microsoft/vcpkg-tool/issues/2198), in their own tracker |
|  | `vcpkg_from_git`; on Windows, by its source, only with the variable also named in `VCPKG_KEEP_ENV_VARS` | **B** | helps | helps |  |
| Homebrew (`brew` clears the environment) | the installer | **A** | helps | helps | none found |
|  | `brew update` when `.git` is missing | **A** | **no help** | helps |  |
| Conan | only `Git.fetch_commit()`; by its source `Git.clone()` runs `git clone` | **B** | helps | helps | none found |
| west (Zephyr) | without a cache | **A** | helps | helps | none found |
| Meson (a special case) | only a wrap with `depth` and a full commit id | **B** | helps | helps | none found |
| go-getter (a special case) | only when the folder is there already | **A** | helps | helps | none found |
| Argo CD 3.7.0-rc1 (does no harm: by its source it falls back to the old lookup) | only a faster lookup of the newest commit | **A** | helps | **no help** | none found |
<!-- /replay -->

The commands of 8 projects passed: CMake, Woodpecker, Buildkite agent, Terraform, Swift Package Manager, CocoaPods, Renovate and Dependabot. Most of them use `git clone`. Dependabot also starts other package managers, which are not covered here.

- With today's git and its old default every sequence passed, so the failures come from the new default and not from a wrong copy.
- "None found" means a few searches in the project's tracker, not proof.
- Error C comes from git: `git clone --revision <commit>` fails when the repository does not have the default format, also with today's git.
- I picked six sequences by lot (Bazel 9.3.3, Dagger, Meson, Prow, Terraform, west), ran them again and read the source of each once more. [All 32 runs](results/replay-again.tsv) came out the same and the commands match.

## A clone made by Git 3.0
Git 3.0 also changes how a repository stores its branches ([reftable](https://git-scm.com/docs/reftable)), and that applies to new clones too. The commits stay SHA-1, but an older program may not open the folder. I cloned an ordinary repository with the preview:

| what opens the clone | |
|---|---|
| git 2.34.1 and 2.43.0 | `unknown repository extension found: refstorage` |
| jj 0.48.0, gitoxide 0.62.0 | `unsupported storage backend, such as reftable` |
| gitui 0.28.1 | `unsupported extension name extensions.refstorage` |
| Git LFS 3.8.1 (a list of files, there were none), starship 1.28.1 | works |

All of them opened a clone made by today's git. `git config --global init.defaultRefFormat files` keeps the old way.

## Try it yourself
The commands of one project against octocat/Hello-World, or all of them without a network. This needs Git's source, built with `make WITH_BREAKING_CHANGES=YesPlease prefix=$HOME/git3 install`:

```
GIT3=$HOME/git3/bin experiments/2026-12-24-git-3/replay/replay.sh checkout
GIT3=$HOME/git3/bin TARGET=local experiments/2026-12-24-git-3/replay/replay.sh all
```

BuildKit, Jenkins and Dagger need Docker and no special git: `experiments/2026-12-24-git-3/whole-tools/buildkit.sh`. The script for npm and pnpm changes the machine, so it runs only on one that is thrown away.

## Who had parts of this before
- [stackness.dev](https://stackness.dev/blog/git-sha-256-repository-compatibility-test-your-stack-before-git-3-0-makes-it-the-default), 7 October 2026, showed the failing `git init` and `git fetch`, told readers to rehearse the new default on a CI runner, gave both repairs, and read in the source that `actions/checkout` relies on the default.
- A user [warned](https://github.com/actions/checkout/issues/1843#issuecomment-7938851925) about `actions/checkout` on 22 December, before it happened to anyone there. I know of no answer from its makers.
- nixpkgs and vcpkg have it in their own trackers, and Bazel has repaired it.
- New here: the tools run whole, the commands of 29 projects with what repairs them, and the everyday tools.

## Limits
- This is not Git 3.0, which is not released and has [no date](https://git-scm.com/docs/BreakingChanges). The commands ran with Git 2.98.0 built with its breaking changes. The whole tools ran with their usual git and only the default hash changed, so other changes in 3.0 can break more.
- Until 24 December the script that changes the default overrode `git -c init.defaultObjectFormat=sha1`. That does not change the results here, because none of the tools I ran with it uses that option.
- actions/checkout v7.0.1 ran twice in each case, but once on the left-over folder. BuildKit, Jenkins and Dagger ran once in each case, npm and pnpm twice, the older commit once. "Private" is imitated, I used no private repository.
- Credentials, submodules and LFS were left out of the commands, and I chose common options. Other options can take another path in the code.
- The failing commands ran against github.com and against a local copy. The two repairs ran against github.com for only some of them; [every run](results/replay.tsv) says where, and [here is what was printed](results/replay-raw.txt).
- CircleCI, Vercel and Heroku do not show the code that fetches a repository, so I know nothing about them.
- An AI copied the commands, wrote the scripts and ran them.

## Status
Status: **exploratory**, 24 Dec 2026, row 42 of [RESEARCH.md](../../RESEARCH.md). The table, the counts and the picture come from the runs: `python3 -I experiments/2026-12-24-git-3/replay/table.py`.
