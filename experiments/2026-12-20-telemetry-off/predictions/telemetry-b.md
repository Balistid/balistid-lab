# telemetry-off, part b: opencode and GitHub Copilot CLI (prediction, frozen before the first counted run)

Lab, 20 Dec 2026. Same question, harness and counting as part a (`../telemetrie-20261220/PREDIKCE.md`): each tool from
npm in a fresh VM, no login, one 180 s interactive session, then a 3600 s idle watch; one run with the defaults and
one with the documented switch; network as host names and bytes through the lab's proxy. n = 1 per cell. A run counts
only if the tool's own process was in at least 3 samples of the session.

| tool | version (npm, sha512 checked) | the switch in "off" runs | its documentation |
|---|---|---|---|
| opencode | 1.19.6 (MIT, anomalyco/opencode) | `OPENCODE_DISABLE_AUTOUPDATE=1` and `OPENCODE_DISABLE_MODELS_FETCH=1` | `packages/web/src/content/docs/cli.mdx` lines 695 and 706 at tag v1.19.6 ("Disable update checks and notices", "Disable fetching models from remote sources"). The docs and the source tree at that tag name no telemetry switch, and the maintainers say the tool has no telemetry (anomalyco/opencode issue 5554), so "off" here is the documented switch for its background network calls |
| GitHub Copilot CLI | 1.0.129 (proprietary) | `COPILOT_TELEMETRY_DISABLED=true` | the tool's own `copilot help environment`, 1.0.129 (stored in `zdroje/`): "set to "true" before startup to disable Copilot-owned GitHub and Entra authentication telemetry process-wide, like `--disable-client-telemetry`. Does not affect independently configured OpenTelemetry, server-side telemetry, or OS/broker telemetry." Its `COPILOT_OFFLINE` ("skips all network access … Requires a local model provider") is offline mode, not the telemetry switch, and is not tested |

**Lab (written before any counted run):**
1. opencode, default: it reaches `models.dev` in the session (80 %). Off: no connection to `models.dev` (70 %), and
   fewer connections in all than the default run (75 %).
2. Copilot CLI, default: signed out, it still reaches at least one GitHub or Microsoft host in the session (85 %).
   Off: it still reaches at least one such host (80 %), because the switch covers only "authentication telemetry";
   fewer bytes up than the default run (55 %).
3. Neither tool leaves a process after its session or sends anything in the idle watch (75 %).

Worth publishing if a host the documentation says the switch stops is still reached, or either tool keeps a process
or sends traffic in the idle watch. Prior work, cited as text: anomalyco/opencode issue 5554 (no telemetry, but calls
to models.dev); github/copilot-cli issue 5148 (periodic OpenTelemetry posts while idle, reported fixed in 1.0.117).
