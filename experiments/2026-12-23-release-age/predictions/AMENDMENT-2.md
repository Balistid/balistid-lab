# Amendment 2, written before the runs it names (24 Dec 2026)
npm's line, `min-release-age=7` in the project's `.npmrc`, in a project of pnpm 12.30.1, Yarn 4.19.0 and Bun 1.5.0: `install`, three runs each.
Known before: another harness, not in the repository, had tried the same with `add` on 24 Dec and the line did nothing.
Guess: all nine runs install the young version, and none of the three tools says anything about it.
