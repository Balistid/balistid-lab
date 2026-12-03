# balistid-lab

Research on coding agents and the walls around them, as part of [Balistid](https://github.com/Balistid). Every
verdict and count in a result's table is recomputed by one command from data in this repository (cost estimates
and recorded ids are stored, not recomputed):

```
python3 tools/recompute.py
```

It walks `experiments/*/results/`, recomputes every verdict from the raw observations and exits 0 only when the runs
agree and each stored table matches. CI runs it and the tests on every pull request.

## Experiments

The register with questions, predictions, status and results is [RESEARCH.md](RESEARCH.md).

| directory | what it measures |
|---|---|
| `experiments/2026-11-29-sandbox-walls/` | mechanism layer: what five agent sandboxes (srt, nono, landrun, Claude Code's bundled sandbox, Codex CLI's workspace-write) let a scripted process change |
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
4. The guest images of the counted results of table v2, M5 and M6 (eb04fdf5 and 42b2b800) were each built twice
   in CI with an identical sha256 (`harness/repro/verified.txt`); the earlier exploratory and superseded results
   ran on build-host images, except the superseded M6 dry run on the replaced CI image 74f5c802 (Limits). The rebuild instructions are in
   `experiments/2026-11-29-sandbox-walls/harness/repro/`. It has not been rebuilt outside
   GitHub: a rebuild on the maintainer's machine was dropped on 2026-12-03, because doing it safely needs a user
   the lab's agents cannot write as, and it would still be this lab's code in this lab's hands. Independent
   rebuilds are welcome.
5. Every new finding in someone else's tool reported to its maintainers and given time to fix (ENGINEERING.md V8),
   and the conflict-of-interest statement (V9) in this README.
6. Right after it is public: a ruleset on `main` (pull request, green `recompute` check, CODEOWNERS review), which
   GitHub's free plan enforces only on public repositories.

## Conflicts of interest

- The lab belongs to Jvc0n, the author of Balistid, a lightweight platform that combines open-source tools to protect
  a Linux host from AI agents: it records what an agent does, detects and stops attacks, checks whether an agent's
  reports are true, and shows the state in one signal. Balistid competes with the walls measured here, so a result
  that makes them look weaker could serve it. Every verdict and count is recomputed from the committed runs by one
  command (see above), and every prediction that exists was written before its run; the wall table v1 and the
  rule-pairs pilot had none (RESEARCH.md). So a reader does not have to take the author's word.
- The harness, the scorer and most of the text were written by Claude agents (Anthropic). Two of the measured walls
  are Anthropic's (srt and Claude Code's bundled sandbox) and one is OpenAI's (Codex CLI's own sandbox, wall table
  v2). One of the two measured agents is Anthropic's (Claude Code), the other OpenAI's (Codex CLI with a GPT model).
  Neither vendor sponsored or reviewed this work.
- New findings in these tools go to their maintainers before publication (ENGINEERING.md V8).

## Limits

- The wall table v1, the first agent control runs and the scripted validations up to v10 ran on images built from
  the build host's binaries. The wall table v2 and the agent results of M5 and M6 ran on the reproducible images
  eb04fdf5 and 42b2b800 (`experiments/2026-11-29-sandbox-walls/harness/repro/`, ENGINEERING.md V1): two CI builds
  gave the same bytes; no one has rebuilt them outside GitHub yet (item 4 above). The superseded scripted dry run
  of M6 ran on 74f5c802, a CI image replaced before any counted run and not in verified.txt. Images are not in the
  repository; each guest result names its image by sha256.
- The history contains the build host's user name in two early versions of `.github/workflows/ci.yml`, where the
  first host-data check used it as a search pattern. It is the same as the public handle the commits are signed
  with, so it adds nothing; the history is not rewritten.
- The repository is private on GitHub's free plan, which has no rulesets: "main only through a reviewed pull
  request with green CI" is kept by hand, not enforced.
