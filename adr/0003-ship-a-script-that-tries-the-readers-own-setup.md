# 0003 — Ship a script that tries the reader's own setup

- Status: proposed (accepted when merged)
- Date: 2026-12-22
- Decided-by: the lead under the maintainer's delegation
- Agent: claude/opus-5.6

## Context

env-guards and env-hooks measured which settings and hooks keep a project's `.env` from Claude Code, each in a made-up home. A reader's
settings differ: several files add up, a path in a rule may not mean what it seems to, a hook may fail without a word. The tables cannot
tell a reader whether their own setup works. Asking the agent to open the real file would send the real keys if it does not.

## Decision

We publish `experiments/2026-12-22-envcheck/envcheck`, one Python file without dependencies. It copies the reader's settings to a
throwaway project with a made-up `.env`, runs the nine calls of env-hooks through the reader's own Claude Code against a fake API on
127.0.0.1, and reports for each call: reached the model, kept, or could not test. In doubt it says "could not test". It is an
experimental lab script, not a product.

## Alternatives considered

- **Kanaries' Rule Tester** (https://docs.kanaries.net/tools/claude-code-permissions-generator) simulates permission rules in the browser.
  It never runs Claude Code, so it cannot show what a sandbox, a hook or `python3` does.
- **A tool that tries a user's own setup on the real client:** ~~I searched on 22 Dec 2026 and found none.~~ Corrected on 23 and
  25 Dec 2026: that was wrong. [agent-secrets](https://github.com/fullstack-school/agent-secrets) (MIT) was there since 7 Dec, and a link to
  its authors' article was in the Lab's notes since the evening of 21 Dec. It sends twelve reads through the real Claude Code with a
  scripted model, and can load one settings file of the reader's. We keep envcheck, because it tests the settings of the user, the
  project and the organization together, with plugins and hooks, on the version that is there, without an install, and it says what to
  change. agent-secrets tries more ways. The README of envcheck compares the two.
- **The harness of env-hooks:** it needs bubblewrap, inotify and pinned files, and it does not read a reader's settings.
- **Only a list of settings to copy:** env-guards has it. It does not show whether the copy works next to the reader's other settings.

## Consequences

- Readers can check a setup that we never measured. No earlier result, prediction or rule changes.
- A false "kept" would give a reader false trust. So the tests compare envcheck with Claude Code itself, and the committed rows carry the
  sha256 of the script they came from: a changed script fails its tests until it is measured again.
- It runs the reader's own hooks and plugins, and it depends on what one version of Claude Code prints. A new version can break it. It
  should then say "could not test".
- CI has no Claude Code. It tests the reading of settings, the judging of made-up runs and the output. The tests on the real client run
  on a machine that has it, before a change is merged.
