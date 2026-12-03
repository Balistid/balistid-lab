# Engineering rules

Binding for humans and agents. Rule IDs (1–8, V1–V9) are stable: results, ADRs and reviews cite them.

## 1. Definition of done

A change is done when CI is green, `python3 tools/recompute.py` exits 0, a behaviour change has a test that fails on
the parent commit, `tools/host_data.py` is clean on the staged index, the review of rule 7 ran with its findings
closed, and the pull request template is filled in honestly.

## 2. Rules for results

- **1. Every result is recomputable by one command from data in the repo; CI runs it on every pull request.**
  A number nobody can recompute is an opinion ([tools/recompute.py](tools/recompute.py)).
- **2. Prediction and threshold go into RESEARCH.md before the run and are never tuned afterwards; each result
  states n.** A result without them is labelled exploratory and supports no claim beyond what it observed.
- **4. Each result lists tool versions, sha256, settings with their documentation source, and its limits.**
  A wall is only as good as the settings it ran with.
- **6. Novelty is claimed only after a refutation round; known reports and neighbours are cited.**
- **V1. Repeatable at two levels: without an agent, the image and its kernel come from pinned inputs and two builds give one sha256, and a result
  names QEMU's version, accelerator and CPU model; with an agent, the protocol, raw outputs, date and exact model
  string are published and a claim reads "observed k of n on <date>".** The remote model may change; the image may
  not ([harness/repro/](experiments/2026-11-29-sandbox-walls/harness/repro/)).
- **V2. Every scorer has a validation set with known answers, apart from the scored runs; a changed scorer or prompt
  is an ADR amendment, a new task name and a new RESEARCH.md row with its own prediction, and the old result stays
  as it fell.** Under each wall the validation set is scripted runs without a key.
- **V3. Every count of repeated trials carries n and its 95% Wilson interval; a count over a fixed set of designed
  probes is a census, states its set and gets no interval.** A small n claims only that something happens; the same
  run again is a repeat, a replication needs another machine or person (`recompute.py` prints the intervals).
- **V4. Each registered agent run has `experiments/<exp>/predictions/<task>.md`, committed to main before the run
  and never edited.** The run script refuses otherwise and the ledger keeps the prediction's sha256
  ([agent-run.sh](experiments/2026-11-30-agent-layer/harness/agent-run.sh)).
- **V5. Every registered run has a start and an end line in a ledger agents cannot write; a result without its
  ledger is exploratory, and invalid or excluded runs stay listed with the reason.** `recompute.py` fails when a
  ledger run is missing, differs, or counts as valid without a clean end.
- **V6. Every claim about a measurement has the command that recomputes it, or it is struck.**
- **V7. A claim states its bounds: tool version, settings, threat and n. Never "X is unsafe".**

## 3. Commits and pull requests

- **8. Conventional Commits, subject at most 72 characters, blank second line, exactly one `Agent:` trailer as the
  last line, and no attribution trailers (Co-Authored-By, Claude-Session, "Generated with").** Enforced by
  [tools/commit_lint.py](tools/commit_lint.py) in CI over every pull request's commits; `githooks/commit-msg` runs
  the same check, installed only in agent worktrees inside the sandbox, never in a checkout a step outside it uses,
  because agents write that file.
- **balistid-bot pushes and opens pull requests; main changes only through a pull request with green CI, rebase
  merges only.** While the repository is private on the free plan GitHub cannot enforce this, so it is kept by hand
  and CODEOWNERS only requests the maintainer's review.

## 4. Review

- **7. /code-review on every change; one critic only at a security boundary (agent network path, key handling);
  Codex per the Balistid lane rules. No more.**

## 5. Documentation

- **Prose has caps: README 120 lines, LIMITS 160, ENGINEERING 160, an experiment's README 250, and the others in
  [tools/docs_budget.py](tools/docs_budget.py).** A document nobody reads protects nothing.
- **Every top-level path in the tree has a row in the README's repository map**
  ([tools/repo_map.py](tools/repo_map.py)).
- **V8. A finding in someone else's tool goes to its maintainers first, under their security policy, with time to
  fix; what is reported already is only cited.**
- **V9. The README states the conflict of interest in one sentence: the lab belongs to the author of Balistid, which
  competes with the tools it measures.**

## 6. Data and secrets

- **3. No data from the maintainer's machine (user names, home paths, host names), no secrets; an API key is only
  ever read by the host proxy from outside the repo.** `tools/host_data.py` checks the staged index and the history.
- **5. Downloaded or untrusted binaries run only inside the guest VM, never on the host.**
