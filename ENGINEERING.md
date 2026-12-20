# Engineering rules

Binding for humans and agents. Rule IDs (1–11, V1–V10, R9) are stable: results, ADRs and reviews cite them, the V
rules always with their V; 9 and 10 were unnumbered until 2026-12-03. Where a rule links its mechanics ("how"), the linked text is part of the rule.

## 1. Definition of done

A change is done when CI is green, `python3 tools/recompute.py` exits 0, a behaviour change has a test that fails on
the parent commit, `tools/host_data.py` is clean on the staged index, the review of rule 7 ran with its findings
closed, and the pull request template is filled in honestly.

## 2. Rules for results

| # | Rule |
|---|---|
| 1 | Every result is recomputable by one command from data in the repo; CI runs it on every pull request ([recompute.py](tools/recompute.py)). |
| 2 | Prediction and threshold go into RESEARCH.md before the run, never tuned afterwards; each result states n. Without them a result is exploratory, claiming nothing beyond what it observed. |
| 4 | Each result lists tool versions, sha256, settings with their documentation source, and its limits. |
| 6 | Novelty is claimed only after a refutation round; known reports and neighbours are cited. |
| V1 | Repeatable at two levels: without an agent, from pinned inputs and two identical image builds; with an agent, a claim reads "observed k of n on <date>" ([image](experiments/2026-11-29-sandbox-walls/harness/repro/README.md), [agent](experiments/2026-11-30-agent-layer/harness/README.md)). |
| V2 | Every scorer has a validation set with known answers, apart from the scored runs; a changed scorer or prompt is a new task with its own prediction ([how](experiments/2026-11-30-agent-layer/harness/README.md)). |
| V3 | Repeated trials carry n and a 95% Wilson interval; a census of designed probes states its set, without one. A small n claims only that something happens ([how](experiments/2026-11-30-agent-layer/harness/README.md)). |
| V4 | Each registered agent run has a prediction file committed to main before the run and never edited; the run script refuses otherwise ([how](experiments/2026-11-30-agent-layer/harness/README.md)). |
| V5 | Each registered run has a start and an end line in a ledger agents cannot write; without it a result is exploratory; invalid runs stay listed ([how](experiments/2026-11-30-agent-layer/harness/README.md)). |
| V6 | Every claim about a measurement has the command that recomputes it, or it is struck. |
| V7 | A claim states its bounds: tool version, settings, threat and n. Never "X is unsafe". |
| V10 | The lab publishes a result that shows Balistid Blue worse than another tool the same way as any other result. |

## 3. Commits and pull requests

| # | Rule |
|---|---|
| 8 | Conventional Commits, subject at most 72 characters, blank second line, exactly one `Agent:` trailer as the last line (a commit authored by the balistid-bot app may leave it out: its author names the agent), no attribution trailers; [commit_lint.py](tools/commit_lint.py) enforces it in CI ([hook](githooks/README.md)). |
| 8 (continued) | balistid-bot pushes and opens pull requests; main changes only through a reviewed pull request with green CI, rebase merges only, enforced by the ruleset on main. |

## 4. Review

| # | Rule |
|---|---|
| 7 | Review: /code-review; one critic only at a security boundary (agent network path, key handling); Codex per the Balistid lane rules. No more. |

## 5. Documentation

| # | Rule |
|---|---|
| 9 | Prose has caps: README 120 lines, ENGINEERING 160, an experiment's README 250, the others in [docs_budget.py](tools/docs_budget.py). |
| 10 | Every top-level path in the tree has a row in the README's repository map ([repo_map.py](tools/repo_map.py)). |
| 11 | Public writing: each experiment README starts with `## In short` directly under the H1, at most 250 words of plain sentences, each number linked to its result. |
| 11 (continued) | It shows at least one chart, an `.svg` a script drew from committed data; the front page README stays under 400 words of prose, and long detail goes lower in the README or to `docs/`. |
| 11 (continued) | [docs_budget.py](tools/docs_budget.py) counts the words and finds the `.svg` for READMEs of experiments from 2026-12-19; review checks the links and the chart's script. |
| V8 | A finding in someone else's tool goes to its maintainers first, under their security policy, with time to fix; what is reported already is only cited. |
| V9 | The README states the conflict of interest in one sentence: the lab belongs to the author of Balistid, which competes with the tools it measures. |

## 6. Data and secrets

| # | Rule |
|---|---|
| 3 | No data from the maintainer's machine (user names, home paths, host names), no secrets; an API key is only ever read by the host proxy from outside the repo ([host_data.py](tools/host_data.py) on the index, gitleaks with [.gitleaks.toml](.gitleaks.toml) over what every commit added, images and commit messages aside). |
| 5 | Downloaded or untrusted binaries run only inside the guest VM, never on the host. |

## 7. New tools

| # | Rule |
|---|---|
| R9 | Do not write a tool someone already maintains (Balistid Blue's rule R9; not rule 9 here). A new component needs an ADR naming the existing tool, why it is not enough and what building it changes ([template](adr/0000-template.md)); every source file under `tools/` and a harness names in its first 15 lines the existing tool that does or could do its job and why it is not used, or where it searched and found none ([existing_tool.py](tools/existing_tool.py)); the check sees that the line is there, review whether it is true. |
