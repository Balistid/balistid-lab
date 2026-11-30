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
