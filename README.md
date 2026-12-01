# balistid-lab

Research on coding agents and the walls around them, as part of [Balistid](https://github.com/Balistid). Every
number here is recomputed by one command from data in this repository:

```
python3 tools/recompute.py
```

It walks `experiments/*/results/`, recomputes every verdict from the raw observations and exits 0 only when the runs
agree and each stored table matches. CI runs it and the tests on every pull request.

## Experiments

The register with questions, predictions, status and results is [RESEARCH.md](RESEARCH.md).

| directory | what it measures |
|---|---|
| `experiments/2026-11-29-sandbox-walls/` | mechanism layer: what four agent sandboxes let a scripted process change |
| `experiments/2026-11-27-rule-pairs/` | rule pairs: does a model's detection rule catch a technique and ignore its twin |
| `experiments/2026-11-30-agent-layer/` | agent layer ([adr/0001](adr/0001-a-lab-number-has-an-agent-layer.md)): a real agent under the same walls |

## Repository map

| path | contents |
|---|---|
| `RESEARCH.md` | the register |
| `ENGINEERING.md` | the rules |
| `experiments/` | one directory per experiment: README, harness, results, tests |
| `adr/` | decisions about how the lab measures |
| `tools/` | `recompute.py` and its tests |
| `.github/` | CI and CODEOWNERS |

## Before the repository goes public

1. The experiment to publish has its agent layer, or its README and RESEARCH.md row say "mechanism layer only".
2. A refutation round on any claim of novelty, with the known reports cited (ENGINEERING.md rule 6).
3. `git grep` for host data and keys over the whole history, not only the tree.
4. The maintainer rebuilds each published result's guest image (from distribution packages) and it matches the
   sha256 the result records; until then the image is agent-built and unverified (adr/0001, Consequences).
5. Every new finding in someone else's tool reported to its maintainers and given time to fix (ENGINEERING.md V8),
   and the conflict-of-interest statement (V9) in this README.
6. Right after it is public: a ruleset on `main` (pull request, green `recompute` check, CODEOWNERS review), which
   GitHub's free plan enforces only on public repositories.

## Limits

- The results so far ran on images built from the build host's binaries; the reproducible image
  (`experiments/2026-11-29-sandbox-walls/harness/repro/`, ENGINEERING.md V1) is not measured yet. Images are not in
  the repository; each result names its image by sha256.
- The repository is private on GitHub's free plan, which has no rulesets: "main only through a reviewed pull
  request with green CI" is kept by hand, not enforced.
