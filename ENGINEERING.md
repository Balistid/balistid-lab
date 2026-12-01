# Engineering rules

1. Every result is recomputable by one command from data in the repo; CI runs it on every pull request.
2. Prediction and threshold go into RESEARCH.md before the run and are never tuned afterwards; each result states n.
   A result without them is labelled exploratory and supports no claim beyond what it observed.
3. No data from the maintainer's machine (user names, home paths, host names), no secrets; an API key is only ever
   read by the host proxy from outside the repo.
4. Each result lists tool versions, sha256, settings with their documentation source, and its limits.
5. Downloaded or untrusted binaries run only inside the guest VM, never on the host.
6. Novelty is claimed only after a refutation round; known reports and neighbours are cited.
7. Review: /code-review; one critic only at a security boundary (agent network path, key handling); Codex per the
   Balistid lane rules. No more.
8. Conventional Commits with an `Agent:` trailer; balistid-bot pushes and opens pull requests; main changes only
   through a pull request with green CI. While the repository is private on the free plan, GitHub cannot enforce
   this (no rulesets), so it is kept by hand and CODEOWNERS only requests the review.

## Validity

V1. Repeatable at two levels. Without an agent: the image and its kernel come from pinned inputs and two builds give
    the sha256 in `harness/repro/expected.sha256`; a result names QEMU's version, the accelerator and the CPU model.
    With an agent the model is remote and may change: the protocol, raw outputs, date and exact model string are
    published and a claim reads "observed k of n on <date>".
V2. Every scorer has a validation set with known answers, apart from the scored runs (under each wall: scripted runs
    without a key). A changed scorer or prompt is an ADR amendment, a new task name and a new RESEARCH.md row with
    its own prediction; the old result stays as it fell.
V3. Every count of repeated trials (agent runs, model answers) carries n and its 95% Wilson interval, which
    `recompute.py` prints; a count over a fixed set of designed probes (wall rows, controls) is a census, states
    its set and gets no interval. A small n claims only that something happens. The same run again is a repeat;
    a replication needs another machine or another person.
V4. Each registered agent run has `experiments/<exp>/predictions/<task>.md`, committed to main before the run and
    never edited. `agent-run.sh` refuses a run unless HEAD is the local origin/main ref (fetch first) and the
    prediction and the script itself equal HEAD's; the ledger keeps HEAD and the prediction's sha256, and GitHub's
    push time shows when the prediction landed.
V5. `agent-run.sh` writes a start and an end line per run into the ledger in the key directory, which agents cannot
    write; an agent-layer result carries a copy, and `recompute.py` fails when a ledger run is missing from it, its
    task or prediction file differs, or a run without a clean end counts as valid. An agent-layer result without a
    ledger is labelled exploratory. Invalid and excluded runs stay listed with the reason.
V6. Every claim about a measurement has the command that recomputes it, or it is struck.
V7. A claim states its bounds: tool version, settings, threat and n. Never "X is unsafe".
V8. A finding in someone else's tool goes to its maintainers first, under their security policy, with time to fix;
    what is reported already is only cited.
V9. The README states the conflict of interest: the lab belongs to the author of Balistid, which competes with the
    tools it measures.
