# Amendment, written before any run of the harness in this directory (23 Dec 2026)
A first pass with a larger harness was done and its results are known; it is not in the repository. This harness is a small rewrite, and the page shows its runs only.
- Commands: install, add, update, frozen install from a lockfile, run once, run once with a cached tool, global install (npm, pnpm), audit fix.
- The young version is 3 days old for every tool, not one hour: the built-in one-day default of pnpm and Yarn then hides nothing, and the control is "nothing set".
- Gate: 7 days, in the project file, in the user file, on the command line (Yarn: a variable). Three runs a cell, clean home.
- Outcome: the version that `node` loads from the project afterwards, or the version of the tool that ran, with the exit code and whether the output names the age.
- One Node, 24.24.0, for npm and Yarn. npm 11.9.0 and 10.9.9 run only the install.
Guess: each cell as in the first pass, which differed from PREDICTIONS.md where the page says so.
