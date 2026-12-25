# Plan of the count
Translated. The original was written and locked by its checksum on 25 December 2026, before the download: `sha256 636ae09c24e45cd1df597d1ace195e646ee22ea8f9dfddb02cb9bfc40dee727f`.

**Why:** Codex 0.180.0 in a cage showed that the older `sandbox_mode` in a trusted project switches off the user's profile with the rule for `.env`, without a warning, also with the ordinary `workspace-write`. In one and the same file the rule holds, so an earlier count (9 of 219 projects have both in one file) puts nobody at risk. Reported before by somebody else: openai/codex issue 64487 (danger-full-access, 0.170.0).

**Question:** in how many public repositories is there a `.codex/config.toml` that would do this?

**Data:** GitHub's code search for "sandbox_mode filename:config.toml path:.codex", by size. One file per repository, only `.codex/config.toml` in the root. No forks. Different texts separately.

**Counted:** a valid `sandbox_mode` at the top level of a readable TOML file, split by value. Separately those that choose `default_permissions` themselves, and those that are only somebody's home settings (dotfiles, the name contains dotfiles or config).

**Guess:** 85 % of the files have a valid one at the top level; of these 75 % workspace-write, 15 % danger-full-access.

**May be said:** only "of the public repositories that the search returned, N", not a share of all. How many people have such a rule in their settings, we do not know. No names.
