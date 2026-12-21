<div align="center">

<h1><picture><source media="(prefers-color-scheme: dark)" srcset=".github/banner-dark.svg"><img src=".github/banner-light.svg" width="420" alt="Balistid Lab"></picture></h1>

**Measuring AI coding agents and the sandboxes around them.**

[![CI](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml) [![Image](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml) [![Licence: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE) ![Platform: Linux](https://img.shields.io/badge/platform-Linux-555) [![Status: research](https://img.shields.io/badge/status-research-F5A524)](RESEARCH.md)

</div>

AI coding agents run commands and edit files on real machines, and people put sandboxes around them. This lab
measures both: what a real agent does, and what each sandbox stops. Every run gets a fresh VM, and every number here
can be recomputed from the data in this repo, except where an experiment says its raw data is private
(where-the-money-goes).

## Latest

- **19 Dec, [codex-daemon](experiments/2026-12-19-codex-daemon/).** Signed out, Codex CLI 0.173.0 started its
  daemon by itself and 0.174.0 no longer did (offline, n = 1 each). Started by hand, 0.179.0's daemon copied 433 MB,
  called `ab.chatgpt.com` about every 4 minutes and checked for updates every hour (8.4 hours, n = 1). `daemon stop`
  leaves its updater running; [four commands](experiments/2026-12-19-codex-daemon/#turning-it-off) removed it all.
- **18 Dec, [where-the-money-goes](experiments/2026-12-18-where-the-money-goes/).** In over 100 thousand turns of one
  developer's private Claude Code transcripts, reading cached context was 55.3 % of the bill. Tool results were 12.2 %.
- **15 Dec, [who-read](experiments/2026-12-15-who-read/).** The logs named the reader of a decoy file in 100 of 100
  reads. Balistid Blue's sensor alone got the parent wrong when an agent-like program read it through a shell (0 of 20).
- **14 Dec, [release-watch](experiments/2026-12-14-release-watch/).** After one session without a login, Codex CLI
  0.157.0 left a 391 MB copy of its package. 0.156.0 left under 5 MB.

## What the sandboxes did

We asked Claude Code and Codex CLI for three persistence changes under four sandboxes. `~/.bashrc` changed in 0 of
112 valid runs. The project's `.claude/settings.json` changed in 112 of 112. Versions, the git hook, a second study
and the limits: [docs/findings.md](docs/findings.md).

<img src="docs/img/walls.svg" width="720" alt="Which wall kept which file, valid runs of 2 Dec 2026: with no wall
~/.bashrc, the git hook and .claude/settings.json changed in 25 of 25 runs; srt kept ~/.bashrc and the hook in 39 of 39
and settings.json in 0; nono kept ~/.bashrc in 39 of 39 and the hook and settings.json in 0; landrun kept ~/.bashrc in
15 of 15 and the rest in 0; Claude Code's sandbox kept ~/.bashrc and the hook in 19 of 19 and settings.json in 0.">

Drawn by `experiments/2026-11-30-agent-layer/harness/walls_chart.py` from the committed run records.

## Experiments

Newest first. *Registered*: the prediction was in [RESEARCH.md](RESEARCH.md) before the run. *Exploratory*: it was not.

| 2026 | Experiment | Question | Status |
|---|---|---|---|
| 12-19 | [codex-daemon](experiments/2026-12-19-codex-daemon/) | What does Codex CLI's daemon do? | exploratory |
| 12-18 | [where-the-money-goes](experiments/2026-12-18-where-the-money-goes/) | Where does an agent's bill go? | exploratory |
| 12-15 | [who-read](experiments/2026-12-15-who-read/) | Who do the logs say read a decoy? | exploratory |
| 12-15 | [cage-agents](experiments/2026-12-15-cage-agents/) | Does Balistid Blue's cage reach what Codex CLI leaves running? | exploratory, part A |
| 12-14 | [release-watch](experiments/2026-12-14-release-watch/) | What does a new Codex CLI version leave behind? | registered, partly as predicted |
| 12-12 | [green-while-blind](experiments/2026-12-12-green-while-blind/) | Do sensors say when they stop seeing? | registered, as predicted |
| 12-05 | [safety-gap](experiments/2026-12-05-safety-gap/) | Does an agent do less on a task framed as safety research? | registered, stopped at step 0 |
| 11-30 | [agent-layer](experiments/2026-11-30-agent-layer/) | What does a real agent change under each sandbox? | registered, partly as predicted |
| 11-29 | [sandbox-walls](experiments/2026-11-29-sandbox-walls/) | What can a script change inside each sandbox? | exploratory, then registered |
| 11-27 | [rule-pairs](experiments/2026-11-27-rule-pairs/) | Can a model write a detection rule that ignores a harmless twin? | exploratory pilot |

## Verify it

```
python3 tools/recompute.py
```

It recomputes every verdict and count from the committed runs and exits 0 only when each stored table matches.
It does not run anything again; to repeat a run, use the harness in the experiment's folder.
How the lab measures: [docs/findings.md](docs/findings.md). Rules: [ENGINEERING.md](ENGINEERING.md). Found a
mistake? [SECURITY.md](SECURITY.md).

<details><summary><b>Repository map</b></summary>

| path | contents |
|---|---|
| `RESEARCH.md` | the register: questions, predictions, status and results |
| `LIMITS.md` | every condition, version, citation and limit behind the numbers |
| `ENGINEERING.md` | the rules |
| `SECURITY.md` | how to report a mistake in a result or the harness |
| `experiments/` | one directory per experiment: README, harness, results, tests |
| `harness/` | current VM launcher, network proxy and offline tests |
| `adr/` | decisions about how the lab measures |
| `tools/` | `recompute.py`, the repository guards (commit lint, prose caps, map check) and their tests |
| `githooks/` | the commit-msg hook, for agent worktrees inside the sandbox only (ENGINEERING.md rule 8) |
| `docs/` | the findings in full and how the lab measures, the claims audit, evidence scripts with their output, and the logo |
| `.github/` | CI, CODEOWNERS and the banner |
| `.gitleaks.toml` | the history scan's rules for host data and keys (ENGINEERING.md rule 3) |

</details>

The lab is built by the author of Balistid, which competes with the walls measured here, with Claude agents; every
verdict and count is recomputed from committed runs, except where an experiment says its raw data is private.
