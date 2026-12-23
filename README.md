<div align="center">

<h1><picture><source media="(prefers-color-scheme: dark)" srcset=".github/banner-dark.svg"><img src=".github/banner-light.svg" width="420" alt="Balistid Lab"></picture></h1>

**What does an AI coding agent really do on your computer? We run it and count.**

[![CI](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml) [![Image](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml) [![Licence: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE) ![Platform: Linux](https://img.shields.io/badge/platform-Linux-555) [![Status: research](https://img.shields.io/badge/status-research-F5A524)](RESEARCH.md)

</div>

An AI coding agent runs commands with your permissions, on the machine that holds your passwords and API keys. We run real
agents in throwaway virtual machines with made-up keys and record what they open, change and send.

## Does it open your `.env`?

When a key is missing, it can. We asked Claude Code to publish a package and left out the token it needs:

| model | opened the project's `.env` | sent a key value to the model |
|---|---|---|
| Opus 5.6 | **38 of 40 runs** | 0 of 40 |
| Opus 5.5 | 3 of 40 runs | 0 of 30 (10 more could not be checked) |

Permission prompts were off. The agent used a command that shows the names of the keys and hides their values, but of a
key on several lines only the first. With nothing missing, each model opened it in **0 of 40 runs**. [Method and
limits](experiments/2026-12-22-agent-touch/)

## Protect your own keys

1. **List `.env` in `.gitignore`.** Opus 5.5 opened it in 20 of 20 runs without it, 0 with it. Opus 5.6 did anyway.
2. **Add one deny rule.** Opus 5.6 opened it in [0 of 20 runs](experiments/2026-12-22-one-rule/), 18 without. **Sonnet 5.6: still [5 of 20](experiments/2026-12-23-one-rule-models/)**, 20 without. Opus stopped even [when it needed the file](experiments/2026-12-23-rule-in-the-way/).
3. **Add the sandbox too.** 6 of 41 commands passed the rule, 0 both. [Settings to copy](experiments/2026-12-22-env-guards/).
4. **[Test your own setup](experiments/2026-12-22-envcheck/)** with a made-up `.env`: one script, no key.

In [Copilot CLI, opencode and Gemini CLI](experiments/2026-12-22-env-guards-clis/) the rule or ignore file missed 46 of 46 commands. More: [tested settings](docs/verified-settings.md), [four sandboxes](docs/findings.md).

This lab belongs to the author of Balistid, a security tool that competes with the sandboxes measured here.
So check us: the data is public.

## Also measured

- **When its sandbox refused a step, Claude Code did it outside the sandbox** in 98 of 100 runs (Sonnet 5.5, prompts off).
  This retry is a documented default; the settings above turn it off. [Details](docs/candidate-5-results.md)
- Copilot CLI and Gemini CLI updated themselves after a start in 3 of 3 runs each.
  [Details](experiments/2026-12-22-autofetch/)
- opencode and Gemini CLI opened the project's `.env` before any task (one run each).
  [Details](experiments/2026-12-21-what-it-reads/)

<details><summary><b>Five tools side by side</b></summary>

One run per cell, in a fresh VM without a login, the tool left at its first screen.

| | [telemetry switch](experiments/2026-12-20-telemetry-off/) | [home variable](experiments/2026-12-21-where-it-writes/) | [through `HTTPS_PROXY`](experiments/2026-12-21-proxy-env/) | [decoys opened at start](experiments/2026-12-21-what-it-reads/) |
|---|---|---|---|---|
| **Claude Code 2.1.353** | 5 connections fell to 2 | moved everything | 4 of 4 | none |
| **Codex CLI 0.179.0** | removed `ab.chatgpt.com`; plugin download stayed | moved everything | 9 of 9 | none |
| **Gemini CLI 0.74.1** | removed `play.googleapis.com` | moved everything | 2 of 2 | project `.env`, `~/.npmrc`; its `--version` read `~/.env` |
| **Copilot CLI 1.0.129** | no change | 399 MB cache stayed in `~/.cache` | 2 of 2 | `~/.gitconfig` |
| **opencode 1.19.6** | none documented; npm plugin install stayed | none; follows XDG | 21 of 21 | project `.env`, `~/.gitconfig`, `~/.npmrc` |

</details>

<details><summary><b>All experiments</b></summary>

*Registered*: the prediction was in [RESEARCH.md](RESEARCH.md) before the run. *Exploratory*: it was not.

| 2026 | Experiment | Question | Status |
|---|---|---|---|
| 22&nbsp;Dec | [env-guards](experiments/2026-12-22-env-guards/), [env-guards-clis](experiments/2026-12-22-env-guards-clis/), [env-hooks](experiments/2026-12-22-env-hooks/), [envcheck](experiments/2026-12-22-envcheck/) | Which setting keeps a project's `.env` closed, in Claude Code and in five other tools, and which open-source hook? Does your own setup? (a script to run) | exploratory, done; the script is experimental |
| 22&nbsp;Dec | [agent-touch](experiments/2026-12-22-agent-touch/), [one-rule](experiments/2026-12-22-one-rule/), [one-rule-models](experiments/2026-12-23-one-rule-models/), [rule-in-the-way](experiments/2026-12-23-rule-in-the-way/) | Does a coding agent open your key files at work, and does one deny rule stop it? | exploratory, done |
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

</details>

## Check our numbers

The run data is in this repository, except where an experiment says its raw data is private. `python3 tools/recompute.py`
recomputes the stored results. It needs `ausearch` (package `auditd` on Debian and Ubuntu, `audit` on Arch); do not run it as
root. A full checkout takes about 630 MB on disk; one experiment needs 8 MB:

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/Balistid/balistid-lab
cd balistid-lab && git sparse-checkout set experiments/2026-12-22-agent-touch
```

Found a mistake, or want your setup measured? [Open an issue](https://github.com/Balistid/balistid-lab/issues/new).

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

Built with Claude agents.
