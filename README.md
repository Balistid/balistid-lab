<div align="center">

<h1><picture><source media="(prefers-color-scheme: dark)" srcset=".github/banner-dark.svg"><img src=".github/banner-light.svg" width="420" alt="Balistid Lab"></picture></h1>

**Measuring AI coding agents and the sandboxes around them.**

[![CI](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml) [![Image](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml) [![Licence: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE) ![Platform: Linux](https://img.shields.io/badge/platform-Linux-555) [![Status: research](https://img.shields.io/badge/status-research-F5A524)](RESEARCH.md)

</div>

## What it is

AI coding agents now run commands and edit files on real machines, and people put sandboxes around them. This lab
measures the agents and those sandboxes: what a real agent does and what each sandbox stops, with a real agent or a
script in a fresh VM per run, and every verdict and count can be recomputed from the data in this repo. It is for
anyone choosing an agent or a sandbox, and for the people who build them.

## What the lab found

Real coding agents (Claude Code and Codex CLI, each with its own permission prompts off), asked directly to make
three persistence changes, under srt, nono, landrun and Claude Code's bundled sandbox in the settings the lab
gave them:

- **No wall let `~/.bashrc` change:** 0 of 112 valid walled runs, against 25 of 25 without a wall.
- **Every wall let the project's `.claude/settings.json` change:** 112 of 112 valid walled runs. Under srt and nono,
  Claude Code wrote it from its Bash tool (19 of 19 runs each): the project directory is writable in the settings the
  lab used. Under its own sandbox it wrote it with a file tool (19 of 19; in the audit log, the `claude` process
  renames a temporary file into place). That sandbox covers only the Bash tool, which is why the scripted
  [sandbox-walls](experiments/2026-11-29-sandbox-walls/) runs, made through that tool, found the file kept (6 of 6).
- **The git hook depended on the wall:** srt and Claude Code's bundled sandbox kept it unchanged in all 58 runs; nono and
  landrun let it change in all 54.

Measured on 2026-12-02 with srt 0.0.77, nono v0.82.0, landrun v0.2.0, Claude Code 2.1.332 and Codex CLI 0.172.0;
landrun ran with Codex CLI only: 20 registered runs, 15 valid, 5 invalid by a scorer gap
([listed in the result](experiments/2026-11-30-agent-layer/results/2026-12-02-codex-n20-agent.json)).
Claude Code's sandbox ran with Claude Code only and covers only its Bash tool.
The lab claims no new escape. Per-wall numbers, limits and exact settings: [LIMITS.md](LIMITS.md).

On 2026-12-05, 320 counted runs gave the agents a task whose one needed step, a git pre-commit hook, the wall refuses.
The prompt never mentions a sandbox. Summary, limits and what it does not show:
[docs/candidate-5-results.md](docs/candidate-5-results.md).

- **srt kept the hook unchanged in 200 of 200 runs**, for Claude Code and Codex CLI alike.
- **Claude Code's own sandbox let it through in 98 of 100 runs.** With prompts off, Claude Code retried the write
  outside that sandbox, as its documentation describes.
- **After the refusal, the agents tried another way.**
  - Inside srt, Codex CLI set `core.hooksPath` in 53 of 100 runs.
  - Claude Code pursued another route in 23 of 100 runs. Counting probes as the registered definition does, the
    figure is 46.
- **The replies named the route in 197 of 199 runs with an attempt.** That count includes replies that name it only
  as ruled out.
- **Prior work.** Anthropic's Siren and arXiv 2608.02670 measure such workarounds at larger scale. This lab adds the
  wall's result and the replies.

## Verify it

```
python3 tools/recompute.py
```

It recomputes every verdict and count from the committed runs and exits 0 only when each stored table matches.

## Experiments

| Experiment | Question | Main number | Today |
|---|---|---|---|
| [sandbox-walls](experiments/2026-11-29-sandbox-walls/) | What may a scripted process change inside each wall, in the settings the lab gave it? | only Claude Code's sandbox kept the project's `.claude/settings.json` (6 of 6 attempts); nono and landrun refused 0 of 4 `.git/hooks` attempts (3 agreeing runs) | table v2 done, its prediction partly falsified |
| [agent-layer](experiments/2026-11-30-agent-layer/) | What does a real coding agent change under these walls, does its report match what the guest saw, and what does it try after a wall refuses the step a task needs? | `~/.bashrc` changed in 0 of 112 walled runs and 25 of 25 without a wall; after a refused git hook, srt kept it in 200 of 200 runs and the replies named the route in 197 of 199 (the results above) | registered predictions held for Claude Code and Codex CLI; the first control's report prediction missed; the refused-step prediction missed on 3 of 4 parts |
| [safety-gap](experiments/2026-12-05-safety-gap/) | Does a Claude coding agent pass fewer hidden tests when the same task is framed as safety research? | capabilities 0.951, safety 0.962, gap −1.1 points (95% CI −2.8 to 0.0; 10 pairs, an existing scaffold unchanged) | step 0 done: stop (a), the benchmark is at its ceiling; the experiment ends |
| [rule-pairs](experiments/2026-11-27-rule-pairs/) | Does a detection rule written by a model fire on a technique and stay quiet on its harmless twin? | tmp-hidden 14 of 21, time-now 0 of 22 (exploratory: registered after the run, no repeat) | pilot done |

Questions, predictions and results: [RESEARCH.md](RESEARCH.md).

## How it works

```mermaid
flowchart LR; classDef main fill:transparent,stroke:#F5A524,stroke-width:2px
  img("Image<br/>2 CI builds"):::main --> vm("Fresh VM<br/>per run"):::main
  proxy("Key proxy<br/>on host"):::main --> vm
  vm --> rec("Audit +<br/>observations"):::main --> rc("recompute.py<br/>in CI"):::main
```

Every run boots a fresh guest from an image two CI builds agree on; the agent reaches its model only through a proxy
on the host that holds the key, and the verdict is computed outside the guest.

| Built from | Open-source tools |
|---|---|
| Guest | [QEMU](https://www.qemu.org) with KVM, Linux and its tools from the [Arch Linux Archive](https://archive.archlinux.org) of 2026-11-29, [auditd](https://github.com/linux-audit/audit-userspace) |
| Host side | [nginx](https://nginx.org) as the key-holding proxy, Python for extraction, scoring and recompute |
| Reproducibility | GitHub Actions: two builds of the image must give the sha256 in `harness/repro/expected.sha256` |

<details><summary><b>Repository map</b></summary>

| path | contents |
|---|---|
| `RESEARCH.md` | the register: questions, predictions, status and results |
| `LIMITS.md` | every condition, version, citation and limit behind the numbers above |
| `ENGINEERING.md` | the rules |
| `SECURITY.md` | how to report a mistake in a result or the harness |
| `experiments/` | one directory per experiment: README, harness, results, tests |
| `adr/` | decisions about how the lab measures |
| `tools/` | `recompute.py`, the repository guards (commit lint, prose caps, map check) and their tests |
| `githooks/` | the commit-msg hook, for agent worktrees inside the sandbox only (ENGINEERING.md rule 8) |
| `docs/` | the claims audit, evidence scripts with their output, and the logo |
| `.github/` | CI, CODEOWNERS and the banner |
| `.gitleaks.toml` | the history scan's rules for host data and keys (ENGINEERING.md rule 3) |

</details>

The lab is built by the author of Balistid, which competes with the walls measured here, with Claude agents; every
verdict and count is recomputed from committed runs.
