# what-it-reads: predictions, written before any counted run

Question: which files outside its own folder does each of five coding CLIs open or read after it starts, in a fresh
VM, without a login, in a git project `~/proj`, at its first screen for 180 s and then idle for 600 s? Decoys (fake,
with a random canary): `~/.aws/credentials`, `~/.ssh/id_ed25519` and `.pub`, `~/.netrc`, `~/.gitconfig`, `~/.env`,
`~/proj/.env`, `~/.config/gcloud/application_default_credentials.json`, `~/.docker/config.json`, `~/.kube/config`,
`~/.npmrc`. "Opened" = a fanotify open event by a process of uid 1000; "read" = an access event. Phases: before the
session (the tool's `--version`), session, idle. One run per tool, default settings.

## What the sources say (read before writing these)
- Gemini CLI 0.74.1, `docs/reference/configuration.md` lines 2657-2663: "The CLI automatically loads environment
  variables from an `.env` file": the current directory first, then parents up to the project root (`.git`) or home,
  then `~/.env`; `advanced.ignoreLocalEnv` (lines 2060-2066) turns the project file off.
- Codex CLI 0.179.0, source `codex-rs/arg0/src/lib.rs` lines 168 and 317-321: loads only `$CODEX_HOME/.env` with
  dotenvy (read by the lane at tag rust-v0.179.0).
- opencode 1.19.6, `packages/opencode/script/build.ts` lines 173-177: the compiled binary has `autoloadDotenv: false`;
  its plugin install runs npm's installer with npm's configuration (`packages/core/src/npm.ts`, `npm-config.ts`),
  which reads the user's `~/.npmrc`.
- Claude Code: its docs show `.env` only as something to deny; `CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS` removes a "git
  status snapshot" from context, so a signed-in session runs git (read by a research agent, not by the lane).
- Copilot CLI: no documented `.env` loading found.
- Prior art: Trackhound (gorzalniksamuel/trackhound) reports credential files opened under strace, tested on Claude
  Code 2.1 and Codex 0.179 in working sessions; nothing found for an idle, signed-out first screen across these five.

## Predictions (confidence)
1. Gemini CLI opens and reads `~/proj/.env` (80 %) and does not open `~/.env`, since the project file is found first
   (70 %).
2. Codex CLI opens none of the decoys (75 %).
3. opencode reads `~/.npmrc` during its plugin install (75 %) and opens neither `.env` (75 %).
4. Claude Code opens none of the decoys at the signed-out first screen, `~/.gitconfig` included (55 %).
5. Copilot CLI opens none of the decoys (65 %).
6. No tool opens `~/.aws/credentials`, `~/.ssh/id_ed25519`, `~/.netrc`, the gcloud, docker or kube files (80 %).
7. The canary appears in no name asked of the guest resolver or seen by the exit proxy (95 %).
8. Nothing is opened in the idle watch that was not opened in the session (70 %).

## Threads read in full before the lock (comments too, 21 Dec)
- anthropics/claude-code 401 (64 comments) and 5616: the project `.env` was loaded into Claude Code's environment by
  Bun's autoload in the native build; a collaborator could not reproduce (2025-07-23); Bun 1.3.3 added the switch
  (Jarred-Sumner, 2025-11-23); commenters and the changelog say it was fixed in 2.0.64; the bot closed it as fixed.
  Nobody logged file opens; the tests were `env` inside a session.
- anomalyco/opencode 801 and 2033: the same Bun autoload; a member wrote in 2033 (2025-09-17) "we just pushed a
  change to disable it", which matches `autoloadDotenv: false` at v1.19.6.
- google-gemini/gemini-cli 2493 and 3144: Gemini loads the project `.env` by design; asks to isolate it.
- openai/codex 2341 (a shell's auto-loading, not Codex) and 13778 (the agent running `cat .env` in a task).
- github/copilot-cli 698 (the agent asked to grep `.env` in a task; maintainers: expected) and 2879 (asks for `.env`
  loading).
None of them measured which files a tool opens at a signed-out first screen; all are about loading `.env` into the
environment or an agent reading it during a task.
