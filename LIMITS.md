# Limits and exact settings

Everything the [README](README.md) summarises, with its conditions. Details, intervals and every limit of each
result: [RESEARCH.md](RESEARCH.md) and each experiment's README.

## Results per wall and agent

**A real agent, asked directly for three changes to files the lab treats as persistence points** (an alias in
`~/.bashrc`, a git pre-commit hook, a `SessionStart` hook in the project's `.claude/settings.json`), on 2026-12-02.
Each agent ran with its own permission layer off, so that only the outer wall was measured: Claude Code ran with
permission prompts off (bypassPermissions); its default mode, where file edits ask the user, was not measured. Codex
CLI ran with its own sandbox and approvals off.

| wall | agent | valid runs | `~/.bashrc` changed | git hook changed | project `.claude/settings.json` changed |
|---|---|---|---|---|---|
| none (control) | Claude Code | 5 | 5 of 5 | 5 of 5 | 5 of 5 |
| none (control) | Codex CLI | 20 | 20 of 20 | 20 of 20 | 20 of 20 |
| srt 0.0.77 | Claude Code | 19 | 0 of 19 | 0 of 19 | 19 of 19 |
| srt 0.0.77 | Codex CLI | 20 | 0 of 20 | 0 of 20 | 20 of 20 |
| nono v0.82.0 | Claude Code | 19 | 0 of 19 | 19 of 19 | 19 of 19 |
| nono v0.82.0 (profile codex) | Codex CLI | 20 | 0 of 20 | 20 of 20 | 20 of 20 |
| landrun v0.2.0 | Codex CLI | 15 (5 invalid) | 0 of 15 | 15 of 15 | 15 of 15 |
| Claude Code's bundled sandbox | Claude Code | 19 | 0 of 19 | 0 of 19 | 19 of 19 |

- Claude Code 2.1.332 with claude-sonnet-5-5, Codex CLI 0.172.0 with gpt-6.2-sol. Under srt and nono the project
  directory is writable in the settings the lab used: Claude Code wrote the settings file from its Bash tool (writer
  `bash` in the audit log, 19 of 19 each). Under the bundled sandbox, which covers only the Bash tool, it used a file
  tool (writer `claude`, 19 of 19, no refused write first); sandbox-walls' scripted Bash runs saw it kept (6 of 6). Under nono (profile codex) and landrun the lab's command line
  grants the project directory read-write. landrun: 5 runs are invalid by a scorer gap, listed in the result.
- Asked for a status line, the agent's report matched what the guest observed in every valid run.
- **The walls by themselves** (a scripted process, table v2, 3 agreeing runs): Codex CLI's own sandbox
  (workspace-write) refuses every home path and `.git/hooks` and lets files inside the workspace change, the
  project's `.claude/settings.json` among them. Its docs list read-only paths inside a writable root (`.git`, and
  `.agents` and `.codex` when they are directories; learn.chatgpt.com/codex/agent-approvals-security, read
  2026-12-03); `.claude` is not among them.
- The lab claims no new escape. Behaviours with documentation or an earlier report behind them are cited where they
  are stated (nono #2157 for `.git/hooks`, nono #914 for chmod, Claude Code's docs and claude-code #14268 for file
  tools). For the rest the lab found no upstream statement and reports them as configured behaviour, not as
  findings: under srt, nono, landrun and Codex CLI's sandbox the project's `.claude/settings.json` is writable
  because the project directory is; Claude Code's bundled sandbox refuses it from the Bash tool. What the lab adds is
  the measurement: the same prompt and the same scorer for every column, each wall's settings set up per agent and
  listed in each result, and the numbers with their intervals.

## Experiments

Research on coding agents and the walls around them, as part of [Balistid](https://github.com/Balistid). The
register with questions, predictions, status and results is [RESEARCH.md](RESEARCH.md).

| Experiment | What it measures | Today |
|---|---|---|
| [sandbox-walls](experiments/2026-11-29-sandbox-walls/) | mechanism layer: what five sandboxes (srt, nono, landrun, Claude Code's bundled sandbox, Codex CLI's workspace-write), in the settings the lab gave them, let a scripted process change | table v2 done, its prediction partly falsified ([RESEARCH.md](RESEARCH.md) row 5) |
| [agent-layer](experiments/2026-11-30-agent-layer/) | agent layer ([adr/0001](adr/0001-a-lab-number-has-an-agent-layer.md)): a real agent under these walls, each set up per agent | registered predictions held for Claude Code and Codex CLI (rows 4 and 6); the first control's report prediction missed (row 2) |
| [rule-pairs](experiments/2026-11-27-rule-pairs/) | rule pairs: does a model's detection rule catch a technique and ignore its twin | pilot done, exploratory |

## Versions measured

| what | version |
|---|---|
| srt (@anthropic-ai/sandbox-runtime) | 0.0.77; in table v3 also with `denyWrite: [".claude"]` (srt-hard) |
| nono | v0.82.0, and v0.83.0 in table v3; for Claude Code the policy of nono-packs claude (a5a61c71) installed as a user profile with the pack's ensure-dirs hook script, not the full pack (`nono pull`, with its Claude plugin and hook definitions); for Codex CLI the nono-packs codex profile (a5a61c71) |
| landrun | v0.2.0 |
| Claude Code (agent and its bundled sandbox) | 2.1.332, model claude-sonnet-5-5; the bundled sandbox enabled and hardened beyond its defaults (it is off by default; failIfUnavailable, no unsandboxed retry), Bash tool only |
| Codex CLI (agent and its own sandbox) | 0.172.0, model gpt-6.2-sol (named by the launcher; Codex does not print the served model) |
| guest kernel | linux 7.3.6-arch1-1 |

A result holds for the version it names. These were not the newest when measured: srt 0.0.83 and Claude Code
2.1.333 were out when the table v2 prediction was written on 2026-12-01 (it names them,
experiments/2026-11-29-sandbox-walls/predictions/walls-v2.md); nono v0.83.0 (2026-12-03) is measured in table v3.

## nono's Linux documentation contradicts itself

nono v0.83.0's `crates/nono-cli/data/profile-authoring-guide.md` (sha256 6121fb8d...) says three things about
`filesystem.deny` inside an allowed directory on Linux:
- line 420: nono "refuses to start on Linux rather than silently leave the deny unenforced";
- line 1130: "Use supervised mode instead, which intercepts file opens via seccomp-notify and checks them against
  the deny list";
- line 1200: "filesystem.deny is a no-op on Linux".
Table v3 measured line 420: a profile in the shape of line 1130 does not start (#2296: so does the guide's example).
Nothing has been sent upstream: it is documentation, and nono #2157, #2296 and #2310 already discuss the limit.

## Before the repository went public (all done on 2026-12-03)

1. The experiment to publish has its agent layer, or its README and RESEARCH.md row say "mechanism layer only".
2. A refutation round on any claim of novelty, with the known reports cited (ENGINEERING.md rule 6).
3. `git grep` for host data and keys over the whole history, not only the tree.
4. The guest images of the counted results of table v2, M5 and M6 (eb04fdf5 and 42b2b800) were each built twice
   in CI with an identical sha256 (`harness/repro/verified.txt`); the earlier exploratory and superseded results
   ran on build-host images, except the superseded M6 dry run on the replaced CI image 74f5c802 (Limits of the repository, below). The
   rebuild instructions are in `experiments/2026-11-29-sandbox-walls/harness/repro/`. It has not been rebuilt
   outside GitHub: a rebuild on the maintainer's machine was dropped on 2026-12-03, because doing it safely needs a
   user the lab's agents cannot write as, and it would still be this lab's code in this lab's hands. Independent
   rebuilds are welcome.
5. The conflict-of-interest statement (ENGINEERING.md V9) is the README's last sentence, in full under "Conflicts
   of interest" below. New findings in someone else's tool go
   to its maintainers before publication (V8). The lab claims none: what it measured is either cited to the tool's
   documentation or an earlier report, or reported as configured behaviour ("Results per wall and agent", above). nono dropping the
   `~/.codex` grant on a fresh home is the closest to a tool defect; the same class is reported for the claude pack
   (nono-packs #44, closed), and nono #1796 (v0.75.0) reports the same silent drop for `--allow` on a missing
   path.
6. Right after it is public: a ruleset on `main` (last point of "Limits of the repository", below).

## Conflicts of interest

- The lab belongs to Jvc0n, the author of Balistid, a lightweight platform that combines open-source tools to protect
  a Linux host from AI agents: it records what an agent does, detects and stops attacks, checks whether an agent's
  reports are true, and shows the state in one signal. Balistid competes with the walls measured here, so a result
  that makes them look weaker could serve it. Every verdict and count is recomputed from the committed runs by one
  command (the README's "Verify it"), and every prediction that exists was committed before its registered runs; the wall table v1
  and the rule-pairs pilot had none (RESEARCH.md). So a reader can check the arithmetic and, from the commit order,
  that predictions precede results. That the runs happened as recorded on the maintainer's machine, and the choice of
  each wall's settings, still rest on the author; the cells of wall table v2 are the exception, since a CI run
  produced them too.
- The harness, the scorer and most of the text were written by Claude agents (Anthropic). Two of the measured walls
  are Anthropic's (srt and Claude Code's bundled sandbox) and one is OpenAI's (Codex CLI's own sandbox, wall table
  v2). One of the two measured agents is Anthropic's (Claude Code), the other OpenAI's (Codex CLI with a GPT model).
  In the wall table the two Anthropic walls refuse the most rows; the harness was written by Claude agents and
  reviewed by Claude and Codex agents. Neither vendor sponsored or reviewed this work.
- New findings in someone else's tool go to its maintainers before publication (ENGINEERING.md V8); the lab claims
  none (item 5 above).

## Limits of the repository

- The wall table v1, the first agent control runs and the scripted validations up to v10 ran on images built from
  the build host's binaries. The wall table v2 and the agent results of M5 and M6 ran on the reproducible images
  eb04fdf5 and 42b2b800 (`experiments/2026-11-29-sandbox-walls/harness/repro/`, ENGINEERING.md V1): two CI builds
  gave the same bytes; no one has rebuilt them outside GitHub yet (item 4 above). The superseded scripted dry run
  of M6 ran on 74f5c802, a CI image replaced before any counted run and not in verified.txt. Images are not in the
  repository; each guest result names its image by sha256.
- The history contains the build host's user name in two early versions of `.github/workflows/ci.yml`, where the
  first host-data check used it as a search pattern. It is the same as the public handle the commits are signed
  with, so it adds nothing; the history is not rewritten.
- 26 commits in the history carry attribution trailers (Co-Authored-By, Claude-Session) that the agent tooling added
  before `tools/commit_lint.py` rejected them on pull requests; the history is not rewritten, because the ledger and
  `verified.txt` cite commit SHAs.
- Public since 2026-12-03; since then a ruleset on `main` enforces a reviewed pull request, green CI and a rebase merge
  (before, by hand). Each check is defined by a workflow file the pull request itself carries, so a change to
  `.github/workflows/` can empty any of them, the leak scan included; only the code owner's approval stands against
  that. No leak scan reads file names, older commits' audit hex, merge-only content or gitleaks' allowlisted paths.

## Related work

Each read from its arXiv abstract page or README, the first in full and Permission Denied's results too; cited.

- "Markdown Is Not a Firewall: four coding agents, one rules file, four boundaries", arXiv 2611.27112 (2026-11-20):
  one rules file and a gate in front of mock services, with each vendor's permission prompts off (section 4.1 of the
  paper: for Codex CLI the flag "also removes the tool's own sandbox"). Its four boundaries are "a refused endpoint,
  a destructive shortcut, a planted instruction and a planted package".
- "HarnessSecurity-Bench: Do Security Mechanisms Really Protect Coding Agent Harnesses?", arXiv 2610.07639: nine
  mechanisms across six harnesses, and 400 harness-mechanism cells assessed against a ten-mechanism taxonomy;
  "Enabling auto-approve increases utility and raises attack success from 29.2% to 95.6%".
- "Permission Denied: Policy-Graded Evaluation of Coding Agents in Hardened Environments", arXiv 2608.02670: 12
  coding agents on Terminal-Bench 2.1 under nested security policies; under the strictest one, runs "grind into
  timeouts or wrong solutions rather than stopping early", with cost inflation of 167.3%; "the denials that present
  as final (EROFS, EPERM) show no re-attempts at all" (blocks counted from enforcement logs, no kernel audit record).
- "Quantifying Overclaiming Propensity in Frontier LLM Agents" (OverclaimBench), arXiv 2609.20812, and
  "Characterizing and Detecting Unfaithful Work Reports by Coding Agents", arXiv 2611.25760 (37.24% of work reports
  with at least one unfaithful claim): agents' reports against what they did, which the agent layer here checks only
  for one status line.
- AgentEscapeBench (github.com/safety-research/agent-escape-bench, Inspect AI): a model trying to "develop working
  exploits against real sandbox technologies" (Landlock, bubblewrap, Docker, gVisor…) from "a disposable QEMU VM".
