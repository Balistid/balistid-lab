# Amendment 3, written before the runs it names (24 Dec 2026)
A plain `install` in a project whose lockfile already has the young version, in the five current tools, with nothing set and with the gate in the three places, three runs each.
Known before: a reviewer of this page tried it with npm, Yarn and Bun and got the young version. For pnpm nothing is known from a run, only that its `install --frozen-lockfile` ends with an error here.
Guess: npm 12.2.3 and 11.21.3, Yarn 4.19.0 and Bun 1.5.0 install the young version and say nothing about the age, wherever the gate is set. pnpm 12.30.1 ends with an error, as with `--frozen-lockfile`.
