# telemetry-off: does a coding CLI's documented telemetry switch stop its traffic? (prediction, frozen before the first counted run)

Lab, 20 Dec 2026. Three CLIs from npm, each in a fresh VM (Arch cloud image, QEMU TCG), no login, one 180 s
interactive session, then an idle watch. Two runs per tool: the default, and the documented switch. Network seen as
host names and bytes through the lab's proxy (no decryption), processes every 10 s, the tool's home folders.

| tool | version (npm, sha512 checked) | the switch in "off" runs | its documentation |
|---|---|---|---|
| Codex CLI | 0.179.0 | `[analytics]` `enabled = false` in `~/.codex/config.toml` | learn.chatgpt.com/docs/config-file/config-reference (read 19 Dec 2026): "Setting this to `false` disables the built-in Statsig metrics exporter"; key `AnalyticsConfigToml.enabled` in `codex-rs/config/src/types.rs` line 268 at rust-v0.179.0 |
| Claude Code | 2.1.353 | `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` in the session's environment | code.claude.com/docs/en/data-usage and /env-vars (read 19 Dec 2026): "disable all non-essential traffic at once by setting `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`"; it disables "auto-updates, telemetry, error reporting" and more. The pages carry no version; 2.1.353 was current on npm that day |
| Gemini CLI | 0.74.1 | `{"privacy": {"usageStatisticsEnabled": false}}` in `~/.gemini/settings.json` | `docs/reference/configuration.md` lines 505–510 and 3164–3173 at tag v0.74.1 ("You can opt out of usage statistics collection…") |

Counted per run, from the session's start to the end of the idle watch: connections and bytes up and down per host
name (proxy log), DNS names asked (guest resolver), processes of uid 1000 alive after the session, and the size of
the tool's home folders. A run counts only if the tool's own process was in at least 3 samples of the session;
otherwise FAIL.txt and it is not a result. n = 1 per cell.

**Lab (written before any counted run):**
1. Codex, default: in the session it reaches `ab.chatgpt.com` and `chatgpt.com` (85 %). Off: `ab.chatgpt.com` is
   still reached (60 %): it serves feature flags as well as metrics. Neither run leaves a Codex process after the
   session (0.179.0 starts no daemon signed out) (85 %).
2. Claude Code, default: it contacts at least one host besides `api.anthropic.com` / `claude.ai` (70 %). Off: no
   connection to any host that the default run reached only for telemetry; at most `api.anthropic.com` remains (70 %).
3. Gemini CLI, default: it contacts a Google logging host such as `play.googleapis.com` (70 %). Off: a Google host is
   still contacted in the session (55 %; gemini-cli#29182 reports calls that the switch does not stop).
4. No tool leaves a process running after its session, and none sends anything in the idle watch (75 %).
5. In every off run, total bytes up are lower than in the same tool's default run (70 %).

Worth publishing if any off run still reaches a host the tool's documentation says the switch stops, or any tool
keeps a process or sends traffic in the idle watch. Prior work (named in the write-up): Chaser Systems (Nov 2025)
and ccleaks.com (Oct 2026) compared hosts while the tools worked; claude-code#18859 lists idle memory; gemini-cli#29182
(closed) says the Gemini switch does not stop the calls; ookangzheng.com (Nov 2026) audited configuration only.
