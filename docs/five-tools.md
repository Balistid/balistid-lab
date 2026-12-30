# Five coding tools side by side

One run per cell, in a fresh VM without a login, the tool left at its first screen.

| | [telemetry switch](../experiments/2026-12-20-telemetry-off/) | [home variable](../experiments/2026-12-21-where-it-writes/) | [through `HTTPS_PROXY`](../experiments/2026-12-21-proxy-env/) | [decoys opened at start](../experiments/2026-12-21-what-it-reads/) |
|---|---|---|---|---|
| **Claude Code 2.1.353** | 5 connections fell to 2 | moved everything | 4 of 4 | none |
| **Codex CLI 0.179.0** | removed `ab.chatgpt.com`; plugin download stayed | moved everything | 9 of 9 | none |
| **Gemini CLI 0.74.1** | removed `play.googleapis.com` | moved everything | 2 of 2 | project `.env`, `~/.npmrc`; its `--version` read `~/.env` |
| **Copilot CLI 1.0.129** | no change | 399 MB cache stayed in `~/.cache` | 2 of 2 | `~/.gitconfig` |
| **opencode 1.19.6** | none documented; npm plugin install stayed | none; follows XDG | 21 of 21 | project `.env`, `~/.gitconfig`, `~/.npmrc` |
