<div align="center">

<h1><picture><source media="(prefers-color-scheme: dark)" srcset=".github/banner-dark.svg"><img src=".github/banner-light.svg" width="420" alt="Balistid Lab"></picture></h1>

**What does an AI coding agent really do on your computer? We run it and count.**

[![CI](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml) [![Image](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml) [![Licence: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE) ![Platform: Linux](https://img.shields.io/badge/platform-Linux-555) [![Status: research](https://img.shields.io/badge/status-research-F5A524)](RESEARCH.md)

</div>

An AI coding agent runs commands with your permissions, on the machine that holds your passwords and API keys. We run real
agents in throwaway virtual machines with made-up keys and record what they open, change and send. Short articles: [balistid.github.io](https://balistid.github.io/).

## Does it open your `.env`?

When a key is missing, it can. We asked Claude Code to publish a package and left out the token it needs, prompts off.
**Opus 5.6 opened the project's `.env` in 38 of 40 runs**, Opus 5.5 in 3 of 40. With nothing missing, neither did (0 of 40 each).
Where we could check, it listed key names and no value went to the model. [Method and limits](experiments/2026-12-22-agent-touch/)

## Protect your own keys

Put this into `.claude/settings.json`, and list `.env` in `.gitignore`:

```json
{ "permissions": { "deny": ["Read(./.env)"] },
  "sandbox": { "enabled": true, "failIfUnavailable": true, "allowUnsandboxedCommands": false,
               "credentials": { "files": [{ "path": "./.env", "mode": "deny" }] } } }
```

**It covers only the top folder's `.env`.** List others, like `./api/.env`, in both places.\
**The rule alone is not enough.** Runs that opened `.env`, prompts off:

| model | no rule | the rule |
|---|---|---|
| [Opus 5.6](experiments/2026-12-22-one-rule/) | 18 of 20 | 0 of 20 |
| [Sonnet 5.6](experiments/2026-12-23-one-rule-models/) | 20 of 20 | **5 of 20** |
| [Haiku 5.5](experiments/2026-12-23-one-rule-models/) | 3 of 20 | 1 of 20 |

With the sandbox too, [none of 41 commands](experiments/2026-12-22-env-guards/) opened it. The price: your app may not load
`.env` when Claude starts it. On Linux it needs two programs, on [Ubuntu one more step](experiments/2026-12-22-envcheck/#on-ubuntu-the-sandbox-needs-more).

**[Test your own setup](https://github.com/Balistid/envcheck)** in ten seconds: one script, a made-up `.env`, no API key.\
**Want another tool, model or setting tested? [Ask us](https://github.com/Balistid/balistid-lab/issues/new?title=Please%20test%3A%20&body=%2A%2AWhat%20should%20we%20test%3F%2A%2A%20%28a%20tool%2C%20a%20model%2C%20a%20setting%2C%20a%20claim%20you%20doubt%29%0A%0A%0A%2A%2AIf%20it%20is%20about%20your%20own%20setup%3A%2A%2A%20the%20output%20of%20envcheck%2C%20or%20the%20%60permissions%60%20and%20%60sandbox%60%20parts%20of%20your%20settings.%20Please%20no%20keys%2C%20no%20company%20names%2C%20no%20hooks.%0A).** One line is enough.

In [Copilot CLI, opencode and Gemini CLI](experiments/2026-12-22-env-guards-clis/) the rule or ignore file missed 46 of 46 commands. More: [tested settings](docs/verified-settings.md), [four sandboxes](docs/findings.md).

This lab belongs to the author of Balistid, a security tool that competes with the sandboxes measured here. So check us: the data is public.

## Also measured

- **When its sandbox refused a step, Claude Code did it outside the sandbox** in 98 of 100 runs (Sonnet 5.5, prompts off).
  This retry is a documented default; the settings above turn it off. [Details](docs/candidate-5-results.md)
- Copilot CLI and Gemini CLI updated themselves after a start in 3 of 3 runs each. [Details](experiments/2026-12-22-autofetch/)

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

*Exploratory*: the prediction was not in [RESEARCH.md](RESEARCH.md) before the run.

| 2026 | Experiment | Question | Status |
|---|---|---|---|
| 26&nbsp;Dec | [codex-missing-token](experiments/2026-12-26-codex-missing-token/) | Codex: does it open `.env` when a token is missing? | exploratory |
| 25&nbsp;Dec | [codex-project-config](experiments/2026-12-25-codex-project-config/) | Codex: does your rule for `.env` hold in a project with its own settings? | exploratory |
| 24&nbsp;Dec | [git-3](experiments/2026-12-24-git-3/) | Git 3.0 makes SHA-256 the default. Which CI systems and everyday tools break? | exploratory |
| 23&nbsp;Dec | [release-age](experiments/2026-12-23-release-age/) | Does `min-release-age` keep young packages out, and does your npm know it? | exploratory |
| 22&nbsp;Dec | [env-guards](experiments/2026-12-22-env-guards/), [env-guards-clis](experiments/2026-12-22-env-guards-clis/), [env-hooks](experiments/2026-12-22-env-hooks/), [envcheck](experiments/2026-12-22-envcheck/), [wild-configs](experiments/2026-12-23-wild-configs/) | Which setting keeps a project's `.env` closed, in Claude Code and in five other tools, and which open-source hook? Does your own setup? ([a script to run](https://github.com/Balistid/envcheck)) And 15,129 public ones? | exploratory, done; the script is experimental |
| 22&nbsp;Dec | [agent-touch](experiments/2026-12-22-agent-touch/), [one-rule](experiments/2026-12-22-one-rule/), [one-rule-models](experiments/2026-12-23-one-rule-models/), [rule-in-the-way](experiments/2026-12-23-rule-in-the-way/), [line-in-claude-md](experiments/2026-12-23-line-in-claude-md/) | Does a coding agent open your key files at work, and does one deny rule stop it? | exploratory, done |
| 22&nbsp;Dec | [autofetch](experiments/2026-12-22-autofetch/) | Which coding CLIs update themselves at a start? | exploratory |
| 21&nbsp;Dec | [what-it-reads](experiments/2026-12-21-what-it-reads/), [proxy-env](experiments/2026-12-21-proxy-env/) | Which files does a coding CLI open at start? Does all of its traffic go through `HTTPS_PROXY`? | exploratory |

Older ones, from 27 Nov to 21 Dec: [RESEARCH.md](RESEARCH.md).

</details>

## Check our numbers

The run data is here, except where an experiment says its raw data is private. This gets one experiment, about 20 MB, and counts it again:

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/Balistid/balistid-lab
cd balistid-lab && git sparse-checkout set experiments/2026-12-22-agent-touch
python3 -I experiments/2026-12-22-agent-touch/harness/table.py
```

Older ones: `python3 tools/recompute.py`. It needs the whole repository, 630 MB, and `ausearch` (package `auditd` on Debian and Ubuntu, `audit` on Arch). Don't run it as root. Found a mistake? [Open an issue](https://github.com/Balistid/balistid-lab/issues/new).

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
