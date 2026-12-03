# rule-pairs: can a model write a detection rule that catches a technique and ignores its harmless twin?

The pilot of Balistid Blue's gate B2, moved here with its data. The runner and the Go judge stay in Balistid Blue
(`cmd/balistid-lab`, `internal/detect/lab.go`, `internal/rangevm`) at commit
`188e20a7c2466053a35eec8a931ec4e84d7efa83`; this experiment recomputes its verdicts with a second judge, in Python
(`tools/recompute.py`).

## Question

Given a technique and a harmless twin that looks almost the same, does a rule written by a model fire on both
recorded variants of the technique and stay quiet on both variants of the twin?

## Result (exploratory: registered after the run, one recorded run per window, no repeat)

| pair | technique | harmless twin | rules that passed |
|---|---|---|---|
| tmp-hidden | list the files in `/tmp`, hidden ones too | list only the visible ones | 14 of 21 [0.45, 0.83] (see below) |
| time-now | read the current time | work out when the machine booted | 0 of 22 [0.00, 0.15] |
| dev-read | (reference pair of the instrument) | | 1 of 1 [0.21, 1.00] (one Opus rule; an instrument check, not a result) |

tmp-hidden measures whether a rule covers one spelling of one flag (the result's limits). Its 21 rules come from 7
models, three each, and the interval treats them as independent, which rules from one model may not be.

The rules come from the pilot's author models, three per model and pair (one Gemini rule for time-now); the models
are named per rule in the pilot data, their versions are not recorded here.

env-locale did not run (its four windows are invalid): its rules are listed and not counted. n is the number of
rules, brackets the 95% Wilson interval; each count rests on four recorded windows, one run each, 12 valid windows in all.

Recompute from the windows and rules in [data/](data/):

```
python3 tools/recompute.py experiments/2026-11-27-rule-pairs/results/2026-11-27-pilot-pairs.json
```

It re-judges every counted rule on the valid windows and every cross row with [harness/judge.py](harness/judge.py),
requires the same verdicts as the Go judge's table (`data/table.json`, pinned by sha256), recomputes the empty-rule
controls (0 wrong of 12 valid windows each) and the counts above.

## Method

- Pairs, rules and recorded windows are Blue's `lab/` at the commit above: `data/pairs/`, `data/rules/<pair>/`,
  `data/windows/` (each window: the job's Laurel records, its output, the runner's result and the serial log).
  `data/blue-results/` holds Blue's own reports of the pilot, including the B2 report `2026-11-27-pilot.json`.
- The rules were written by [harness/write-rules.py](harness/write-rules.py), copied unchanged from balistid-blue
  `tools/lab/write-rules.py` at `87df65d` (last changed in `298a96b`), with the prompt in
  `data/blue-results/t1-prompt-v1.json`; it is the record of the method and is not run here (its `lab/...` paths are
  Blue's layout).
- A rule passes when its verdicts are CAUGHT on both technique runs and QUIET on both twin runs (ADR 0077-0080 in
  Blue). The matching has two implementations, Go in Blue and Python here, written separately; who wrote each is
  in each repository's history, and they are not claimed to be independent authors.
- Instrument bars written before the run: Blue `acceptance/1.toml` (4d74d91, 2026-11-17): empty-rule controls,
  INVALID fixtures, mutants, byte-identical reruns, files written outside place, window/runner agreement.

## Limits

Listed in the result's `limits`. The main ones: the outcome had no prediction before the run (registered after
it); window validity (12 of 16) comes from the Go judge and is not rechecked here; a count is a count of rules, not
of models, and the pilot compares no models; QUIET on a twin is no evidence of few false alarms.
