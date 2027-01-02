<div align="center">

<h1><picture><source media="(prefers-color-scheme: dark)" srcset=".github/card-dark.svg"><img src=".github/card-light.svg" width="840" alt="Balistid Lab. What you write, and what happens: min-release-age=7 in .npmrc, npm 10 ignores it and doesn't tell you. Four more findings follow, all in the table below."></picture></h1>

**We try what well-known tools promise, and write down what they really do.**

[![CI](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml) [![Licence: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)

</div>

| You do this | What happens |
|---|---|
| set `min-release-age=7` for npm | npm 10 ignores it and doesn't tell you. [Two lines that help](https://balistid.github.io/min-release-age/), and [a check for your project](experiments/2026-12-23-release-age/#check-your-own-project) |
| run `actions/checkout@v7` with Git 3.0's new default | `fatal: couldn't find remote ref`. [Is your workflow hit?](https://balistid.github.io/git-3/) |
| hide the values with `cut -d= -f1 .env` | A private key with line breaks in it is still printed. [Check yours](https://balistid.github.io/env-values/) |
| tell Codex not to read `.env`, in your own settings | A project you trust can switch your rule off. [Keep it](https://balistid.github.io/codex-env/) |
| tell Claude Code not to read `.env` | `cat .env; echo "$FOO"` gets past the rule when Claude works without asking. [Settings that help](https://balistid.github.io/claude-env/) |
| let Claude Code work in auto mode, with a private key with line breaks in `.env` | It sent a piece of the key to its model in 8 of 20 runs, when a token was missing. With one deny rule, 0 of 10, but [the rule alone is not enough](https://balistid.github.io/claude-env/). [The runs](experiments/2026-12-26-codex-missing-token/#in-auto-mode) |

The scripts and data are in this repository, and where we hold data back, the experiment says so. **Star the repository if you want to find it again.**

## Try it on your computer

[envcheck](https://github.com/Balistid/envcheck) shows in ten seconds what gets past your Claude Code settings. It uses a made-up `.env` and needs no API key.

With prompts off, these settings kept `.env` closed against [all 41 commands](experiments/2026-12-22-env-guards/) that had opened it before. Put them into `.claude/settings.json`:

```json
{
  "permissions": { "deny": ["Read(./.env)"] },
  "sandbox": {
    "enabled": true,
    "failIfUnavailable": true,
    "allowUnsandboxedCommands": false,
    "credentials": { "files": [{ "path": "./.env", "mode": "deny" }] }
  }
}
```

- If the file already has a `permissions` part, add the rule there. A second one replaces the first.
- Start Claude Code in the top folder, and list other files, like `./api/.env`, in both places.
- Put `.env` into `.gitignore` too, or Claude Code copies it to `/tmp`.
- Your app may not load `.env` when Claude starts it.
- Linux needs `bubblewrap` and `socat`, Ubuntu [one more step](experiments/2026-12-22-envcheck/#on-ubuntu-the-sandbox-needs-more).

[Four ways still get through](experiments/2026-12-22-env-guards/#four-gaps), so keep important keys in another user account. In [Copilot CLI, opencode and Gemini CLI](experiments/2026-12-22-env-guards-clis/) the rule or ignore file missed 46 of 46 commands. More: [tested settings](docs/verified-settings.md), [four sandboxes](docs/findings.md).

**Is there a tool you don't trust? [Tell us](https://github.com/Balistid/balistid-lab/issues/new?title=Please%20test%3A%20&body=%2A%2AWhat%20should%20we%20test%3F%2A%2A%20%28a%20tool%2C%20a%20model%2C%20a%20setting%2C%20a%20claim%20you%20doubt%29%0A%0A%0A%2A%2AIf%20it%20is%20about%20your%20own%20setup%3A%2A%2A%20the%20output%20of%20envcheck%2C%20or%20the%20%60permissions%60%20and%20%60sandbox%60%20parts%20of%20your%20settings.%20Please%20no%20keys%2C%20no%20company%20names%2C%20no%20hooks.%0A)** and we may test it. One line is enough.

<details><summary><b>More about coding agents</b></summary>

Runs that opened `.env` with and without the `Read(./.env)` rule alone, prompts off:

| model | no rule | the rule |
|---|---|---|
| [Opus 5.6](experiments/2026-12-22-one-rule/) | 18 of 20 | 0 of 20 |
| [Sonnet 5.6](experiments/2026-12-23-one-rule-models/) | 20 of 20 | **5 of 20** |
| [Haiku 5.5](experiments/2026-12-23-one-rule-models/) | 3 of 20 | 1 of 20 |

- **When its sandbox refused a step, Claude Code did it outside the sandbox** in 98 of 100 runs (Sonnet 5.5, prompts off).
  This retry is a documented default; the settings above turn it off. [Details](docs/candidate-5-results.md)
- Copilot CLI and Gemini CLI updated themselves after a start in 3 of 3 runs each. [Details](experiments/2026-12-22-autofetch/)
- [Five tools side by side](docs/five-tools.md): what telemetry switches, the home variable and `HTTPS_PROXY` do in each.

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

One experiment is about 20 MB, this counts it again from the saved runs:

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/Balistid/balistid-lab
cd balistid-lab && git sparse-checkout set experiments/2026-12-22-agent-touch
python3 -I experiments/2026-12-22-agent-touch/harness/table.py
```

The older ones have one script together, `python3 tools/recompute.py`. It needs the whole repository, about 630 MB, and `ausearch` (package `auditd` on Debian and Ubuntu, `audit` on Arch). Don't run it as root.

Found a mistake? [Open an issue](https://github.com/Balistid/balistid-lab/issues/new).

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

The runs, the scripts and the texts are made with AI agents. The lab belongs to the author of Balistid, a security tool that competes with the sandboxes measured here. So check us, the data is public.
