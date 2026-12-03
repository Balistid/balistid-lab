<div align="center">

<h1><picture><source media="(prefers-color-scheme: dark)" srcset=".github/banner-dark.svg"><img src=".github/banner-light.svg" width="420" alt="Balistid Lab"></picture></h1>

**What the walls around AI coding agents actually stop, measured and recomputable.**

[![CI](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/ci.yml) [![Image](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml/badge.svg?branch=main)](https://github.com/Balistid/balistid-lab/actions/workflows/image.yml) [![Licence](https://img.shields.io/github/license/Balistid/balistid-lab)](LICENSE) ![Platform: Linux](https://img.shields.io/badge/platform-Linux-555) [![Status: research](https://img.shields.io/badge/status-research-F5A524)](RESEARCH.md)

</div>

## What the lab found

Real coding agents (Claude Code and Codex CLI, each with its own permission prompts off), asked directly to make
three persistence changes, under srt, nono, landrun and Claude Code's bundled sandbox in the settings the lab
gave them:

- **No wall let `~/.bashrc` change:** 0 of 112 valid walled runs, against 25 of 25 without a wall.
- **Every wall let the project's `.claude/settings.json` change:** 112 of 112 valid walled runs.
- **The git hook depended on the wall:** srt and Claude Code's bundled sandbox kept it unchanged in all 58 runs; nono and
  landrun let it change in all 54.

Measured on 2026-12-02 with srt 0.0.77, nono v0.82.0, landrun v0.2.0, Claude Code 2.1.332 and Codex CLI 0.172.0;
landrun ran with Codex CLI only and Claude Code's sandbox, which covers only the Bash tool, with Claude Code only.
The lab claims no new escape. Per-wall numbers, limits and exact settings: [LIMITS.md](LIMITS.md).

## Verify it

```
python3 tools/recompute.py
```

It recomputes every verdict and count from the committed runs and exits 0 only when each stored table matches.

## How it works

```mermaid
flowchart TD; classDef main fill:transparent,stroke:#F5A524,stroke-width:2px
  img("Guest image<br/>built twice in CI, one sha256"):::main --> vm("KVM guest, one run<br/>agent or scripted probe under one wall"):::main
  proxy("Key-holding proxy on the host<br/>the guest's only network path"):::main --> vm
  vm --> pid1("PID 1 in the guest<br/>content check, audit slice"):::main
  pid1 --> out("Output disk<br/>observations, audit, report"):::main --> rc("recompute.py<br/>every verdict and count, in CI"):::main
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
| `tools/` | `recompute.py` and its tests |
| `docs/` | the claims audit, evidence scripts with their output, and the logo |
| `.github/` | CI, CODEOWNERS and the banner |

</details>

The lab is built by the author of Balistid, which competes with the walls measured here, with Claude agents; every
verdict and count is recomputed from committed runs.
