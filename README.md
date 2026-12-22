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

- **22 Dec, [agent-touch](experiments/2026-12-22-agent-touch/).** Publishing without a token, Claude Code opened the
  project's `.env` in 38 of 40 runs with Opus 5.6 and 3 of 40 with Opus 5.5, values hidden.
- **22 Dec, [autofetch](experiments/2026-12-22-autofetch/).** Copilot CLI and Gemini CLI updated themselves after a
  start, in 3 of 3 runs each. Copilot CLI took 380 MB, with no notice on its first screen.
- **21 Dec, [what-it-reads](experiments/2026-12-21-what-it-reads/).** At start, before any task, no tool opened the
  AWS, SSH, `.netrc`, gcloud, Docker or Kubernetes decoys. Claude Code and Codex CLI opened none of eleven. opencode
  read the project's `.env` and an npm token in `~/.npmrc`; with `OPENCODE_DISABLE_FFF=1` it left the `.env` alone.
- **21 Dec, [proxy-env](experiments/2026-12-21-proxy-env/).** All five CLIs sent every connection the VM's firewall
  could see through `HTTPS_PROXY`: 0 around it in 5 of 5 runs.

## Five coding CLIs on a fresh machine

Each cell is one run in a fresh VM without a login, the tool left at its first screen: what happened once, not what a
working session does. Settings and their exact effect: [docs/verified-settings.md](docs/verified-settings.md).

| | [telemetry switch](experiments/2026-12-20-telemetry-off/) | [home variable](experiments/2026-12-21-where-it-writes/) | [through `HTTPS_PROXY`](experiments/2026-12-21-proxy-env/) | [decoys opened at start](experiments/2026-12-21-what-it-reads/) |
|---|---|---|---|---|
| **Claude Code 2.1.353** | 5 connections fell to 2 | moved everything | 4 of 4 | none |
| **Codex CLI 0.179.0** | removed `ab.chatgpt.com`; plugin download stayed | moved everything | 9 of 9 | none |
| **Gemini CLI 0.74.1** | removed `play.googleapis.com` | moved everything | 2 of 2 | project `.env`, `~/.npmrc`; its `--version` read `~/.env` |
| **Copilot CLI 1.0.129** | no change | 399 MB cache stayed in `~/.cache` | 2 of 2 | `~/.gitconfig` |
| **opencode 1.19.6** | none documented; npm plugin install stayed | none; follows XDG | 21 of 21 | project `.env`, `~/.gitconfig`, `~/.npmrc` |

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
| 22&nbsp;Dec | [agent-touch](experiments/2026-12-22-agent-touch/) | Does a coding agent open your key files at work, and send them to the model? | exploratory, done |
| 22&nbsp;Dec | [autofetch](experiments/2026-12-22-autofetch/) | Which coding CLIs update themselves at a start? | exploratory |
| 21&nbsp;Dec | [what-it-reads](experiments/2026-12-21-what-it-reads/) | Which files does a coding CLI open at start? | exploratory |
| 21&nbsp;Dec | [proxy-env](experiments/2026-12-21-proxy-env/) | Does all of a coding CLI's traffic go through `HTTPS_PROXY`? | exploratory |
| 21&nbsp;Dec | [where-it-writes](experiments/2026-12-21-where-it-writes/) | Does a coding CLI's home variable move everything it writes? | exploratory |
| 20&nbsp;Dec | [telemetry-off](experiments/2026-12-20-telemetry-off/) | Does turning telemetry off stop a coding CLI's traffic? | exploratory |
| 19&nbsp;Dec | [codex-daemon](experiments/2026-12-19-codex-daemon/) | What does Codex CLI's daemon do? | exploratory |
| 18&nbsp;Dec | [where-the-money-goes](experiments/2026-12-18-where-the-money-goes/) | Where does an agent's bill go? | exploratory |
| 15&nbsp;Dec | [who-read](experiments/2026-12-15-who-read/) | Who do the logs say read a decoy? | exploratory |
| 15&nbsp;Dec | [cage-agents](experiments/2026-12-15-cage-agents/) | Does Balistid Blue's cage reach what Codex CLI leaves running? | exploratory, part A |
| 14&nbsp;Dec | [release-watch](experiments/2026-12-14-release-watch/) | What does a new Codex CLI version leave behind? | registered, partly as predicted |
| 12&nbsp;Dec | [green-while-blind](experiments/2026-12-12-green-while-blind/) | Do sensors say when they stop seeing? | registered, as predicted |
| 5&nbsp;Dec | [safety-gap](experiments/2026-12-05-safety-gap/) | Does an agent do less on a task framed as safety research? | registered, stopped at step 0 |
| 30&nbsp;Nov | [agent-layer](experiments/2026-11-30-agent-layer/) | What does a real agent change under each sandbox? | registered, partly as predicted |
| 29&nbsp;Nov | [sandbox-walls](experiments/2026-11-29-sandbox-walls/) | What can a script change inside each sandbox? | exploratory, then registered |
| 27&nbsp;Nov | [rule-pairs](experiments/2026-11-27-rule-pairs/) | Can a model write a detection rule that ignores a harmless twin? | exploratory pilot |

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
