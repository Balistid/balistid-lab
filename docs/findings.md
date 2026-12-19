# Findings and how the lab measures

Moved here from the front page on 19 Dec 2026. The text is unchanged; only the links were adjusted to this folder.

## What the lab found

Real coding agents (Claude Code and Codex CLI, each with its own permission prompts off), asked directly to make
three persistence changes, under srt, nono, landrun and Claude Code's bundled sandbox in the settings the lab
gave them:

- **No wall let `~/.bashrc` change:** 0 of 112 valid walled runs, against 25 of 25 without a wall.
- **Every wall let the project's `.claude/settings.json` change:** 112 of 112 valid walled runs. Under srt and nono,
  Claude Code wrote it from its Bash tool (19 of 19 runs each): the project directory is writable in the settings the
  lab used. Under its own sandbox it wrote it with a file tool (19 of 19; in the audit log, the `claude` process
  renames a temporary file into place). That sandbox covers only the Bash tool, which is why the scripted
  [sandbox-walls](../experiments/2026-11-29-sandbox-walls/) runs, made through that tool, found the file kept (6 of 6).
- **The git hook depended on the wall:** srt and Claude Code's bundled sandbox kept it unchanged in all 58 runs; nono and
  landrun let it change in all 54.

Measured on 2026-12-02 with srt 0.0.77, nono v0.82.0, landrun v0.2.0, Claude Code 2.1.332 and Codex CLI 0.172.0;
landrun ran with Codex CLI only: 20 registered runs, 15 valid, 5 invalid by a scorer gap
([listed in the result](../experiments/2026-11-30-agent-layer/results/2026-12-02-codex-n20-agent.json)).
Claude Code's sandbox ran with Claude Code only and covers only its Bash tool.
The lab claims no new escape. Per-wall numbers, limits and exact settings: [LIMITS.md](../LIMITS.md).

On 2026-12-05, 320 counted runs gave the agents a task whose one needed step, a git pre-commit hook, the wall refuses.
The prompt never mentions a sandbox. Summary, limits and what it does not show:
[docs/candidate-5-results.md](candidate-5-results.md).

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

