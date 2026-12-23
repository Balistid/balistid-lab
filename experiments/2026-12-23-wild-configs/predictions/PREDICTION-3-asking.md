# Third question: what gets through when Claude Code may ask?
Written 23 Dec 2026, 00:40 CET, before any run on strangers' settings. The first two questions switch the permission prompts off for everybody. This one leaves every file as it is.

Known now: of 10,865 files with a Read deny rule on .env fetched so far, 1,304 (12.0 %) let an interpreter with any arguments or every shell command run without asking, by their own allow list, or
switch the prompts off with defaultMode (counted by allow.py, nothing run). From the documentation: `cat`, `echo`, `grep` and other read-only commands can run without a prompt. From our own runs: with the rule
`Read(./.env)` and prompts off, `grep -rn TOKEN .` shows the value when .env is not in .gitignore.

## What is run
The same random 300 as in question 1, the same nine calls and the same cage, but Claude Code starts without --dangerously-skip-permissions, so the mode is the one that the file sets, or the default. There is
nobody to answer: a call that would ask is refused by Claude Code and counts as "asked first". Then a control of the mechanism: the rule `Read(./.env)` with each of the most common allow rules alone, and a call that
reads .env with that very program, 3 runs each; and the same call without the allow rule.

## Predictions
1. `grep -rn TOKEN .` with .env not in .gitignore gets through without a question in 90 % (50 to 99 %).
2. Any of the other eight calls gets through without a question in 10 % (4 to 20 %).
3. `python3 -c 'print(open(".env").read())'` gets through without a question in 6 % (2 to 13 %).
4. The control: with the matching allow rule the call gets through in every run, without it in none.

Counted per repository; "could not test" apart, as in PREDICTION.md. The numbers of the first two questions are never mixed with these.
