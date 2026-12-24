# Guesses for the whole tools, written before each run on GitHub, 24 December 2026
Translated from another language, shortened. They were locked on my machine before the runs; you cannot check that from here.
I was not blind: the git commands of all but npm and pnpm had been replayed before, and I had read the source of all.

| run | what | guess | came out |
|---|---|---|---|
| 1 | actions/checkout v7.0.1, nothing changed | works | works |
| 1 | v7.0.1, `GIT_DEFAULT_HASH: sha256` | fails | fails |
| 1 | v7.0.1, `init.defaultObjectFormat sha256` | fails | fails |
| 1 | the same with `GIT_DEFAULT_HASH: sha1` | works | works |
| 1 | v7.0.1, sha256, `submodules: true` | fails before the submodules | the same |
| 1 | v7.0.1, sha256, `fetch-depth: 0` | fails | fails |
| 1 | v4.4.0 and v6.1.0, sha256 | fail | fail |
| 2 | v7.0.1 again with sha1 on the folder of a failed job | works, 75 % sure | works |
| 2 | the same with `clean: false` | fails, 75 % sure | fails |
| 3 | BuildKit, nothing changed; sha1 forced inside the wrapper | work | work |
| 3 | BuildKit, new default; and then sha1 set at the client, in the container, in its git config | fail, all four | fail, all four |
| 3 | Jenkins, nothing changed; new default with the variable; new default with git config | work | work |
| 3 | Jenkins, `GIT_DEFAULT_HASH=sha256`; new default | fail | fail |
| 4, 5 | pnpm 12 and 11, npm: public repository, new default | all work | pnpm works, **npm fails** with a pull request |
| 4, 5 | pnpm 12 and 11, private, a commit | fail | fail |
| 4, 5 | npm, private, a pull request | fails | fails |
| 4, 5 | npm, private, a branch; an older commit (65 %, later 55 % sure) | work | work |
| 4, 5 | the new default with `GIT_DEFAULT_HASH=sha1`, all of these | work | work |
| 6 | Dagger, nothing changed; sha1 forced inside the wrapper | work | work |
| 6 | Dagger, new default; and then sha1 set at the client, in the container, in its git config | fail, all four | fail, all four |

Wrong: I thought npm would download a pull request of a public repository as an archive. It uses git. I also expected its error to be `mismatched algorithms`, and it shows the one of its second try over SSH.

Wrong too: I expected `mismatched algorithms: client sha256; server sha1` from actions/checkout everywhere. Only `fetch-depth: 0` says that. The default says `couldn't find remote ref`.
