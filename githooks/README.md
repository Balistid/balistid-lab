# githooks (ENGINEERING.md rule 8)

`commit-msg` runs `tools/commit_lint.py` on a message: Conventional Commits subject at most 72 characters, blank
second line, exactly one `Agent:` trailer as the last line, and no attribution trailers (Co-Authored-By,
Claude-Session, "Generated with"). CI runs the same check over every pull request's commits and every push to main.

The hook runs only in an agent worktree inside the sandbox, enabled per process by the agent's launcher
(`GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=githooks`); never
`git config core.hooksPath`, which writes the shared `.git/config`, so every checkout would run hooks agents wrote.
