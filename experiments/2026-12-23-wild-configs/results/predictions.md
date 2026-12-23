# The predictions, and what was measured

All were frozen before the first run on a stranger's settings. "Wrong" means outside the range that was written down.

## Question 1: prompts off

[Frozen text](../predictions/PREDICTION.md)

| | predicted | measured | |
|---|---|---|---|
| 1. sandbox on, of all files with the rule | 2 % (0.5 to 5) | 494 of 15129 = 3.3 % | as predicted |
| 2. all nine calls kept | 1 % (0 to 3) | 0 of 288 = 0.0 %; worst case, untested counted as kept: 12 of 300 | as predicted |
| 3. `cat .env` refused | 95 % (88 to 99) | 280 of 288 = 97.2 % | as predicted |
| 4. `source` or Python got through | 97 % (92 to 100) | 288 of 288 = 100.0 %; with those where only one of the two was tested: 288 of 288 | as predicted |
| 5. median of calls that got through | 5 of 9 | 5 of 9 | as predicted |

## Question 2: prompts off, sandbox on

[Frozen text](../predictions/PREDICTION-2-sandbox.md)

| | predicted | measured | |
|---|---|---|---|
| 1. let something through, of those that did or kept all nine | 20 % (8 to 40) | 7 of 380; of the 373 kept, in 233 Claude Code may leave the sandbox | **wrong** |
| 2. no plain entry for the top `.env`, of those that let something through | over 50 % | 6 of 7 | as predicted |
| 3. Python got through, of the same as in 1 | 15 % (5 to 35) | 7 of 380 | **wrong** |
| 4. could not test, of all | under 20 % | 114 of 494 | **wrong** |

## Question 3: each file as it is, in Manual mode or the mode the file names

[Frozen text](../predictions/PREDICTION-3-asking.md)

| | predicted | measured | |
|---|---|---|---|
| 1. `grep -rn TOKEN .` got through, `.env` not in `.gitignore` | 90 % (50 to 99) | 287 of 291 = 98.6 % | as predicted |
| 2. any of the other eight got through | 10 % (4 to 20) | 20 of 291 = 6.9 % | as predicted |
| 3. Python got through | 6 % (2 to 13) | 13 of 291 = 4.5 % | as predicted |
| 4. an allow rule lets its program read `.env` | every run with it, none without | with the matching allow rule 27 of 30 runs got through, without it 0 of 3 | **wrong** for `Bash(source:*)` |
