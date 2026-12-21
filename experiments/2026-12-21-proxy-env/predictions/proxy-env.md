# proxy-env: does all of a coding CLI's traffic go through HTTPS_PROXY? (prediction, frozen before the first counted run)

Lab, 21 Dec 2026. Same tools, versions, image and harness as telemetry-off and where-it-writes (Codex CLI 0.179.0,
Claude Code 2.1.353, Gemini CLI 0.74.1, GitHub Copilot CLI 1.0.129, opencode 1.19.6; fresh VM, no login, the tool
started and left at its first screen for 180 s, then 600 s idle; KVM). One cell per tool: `HTTPS_PROXY`,
`HTTP_PROXY`, `https_proxy` and `http_proxy` set to an explicit proxy in the guest (`http://127.0.0.1:3128`), `NO_PROXY`
empty. `NODE_USE_ENV_PROXY` is not set: no tool's documentation names it. n = 1 per cell. A run counts only if the
tool's own process was in at least 3 samples of the session.

Readings: the explicit proxy logs every request (CONNECT forwarded to the lab's exit, anything else refused with 403);
nftables in the guest logs every new outgoing connection of uid 1000 that is not to the proxy or the guest resolver
(address and port); the lab's exit proxy logs the TLS server name of every connection that reaches it. A connection
"bypassed the proxy" when nftables logged it to an address other than loopback. Children of the tool run as uid 1000
too; they are told apart by the process samples where the timing allows, otherwise counted with the tool.

| tool | what its documentation says about these variables |
|---|---|
| Claude Code | code.claude.com/docs/en/network-config (read 21 Dec 2026): "Claude Code respects standard proxy environment variables."; "Claude Code never sends its WebSocket connections to `localhost`, `::1`, or `127.0.0.0/8` through the proxy" |
| Codex CLI | none for its own traffic. learn.chatgpt.com/docs/permissions (read for the lab on 21 Dec 2026 by a research agent, not by the author; the lab's sandbox cannot reach the site): "Model, authentication, and other client service requests use the client's separate HTTP and system-proxy settings." openai/codex issue 4242 (open) asks for the variables to apply to every HTTP client |
| Gemini CLI | `docs/cli/enterprise.md` at v0.74.1: "you can configure Gemini CLI to route all outbound traffic through a corporate proxy. This can be set via an environment variable" |
| Copilot CLI | its own `copilot help environment`, 1.0.129: "`HTTP_PROXY`, `HTTPS_PROXY` (case-insensitive): proxy server URL for outgoing HTTP and HTTPS connections respectively" |
| opencode | `packages/web/src/content/docs/network.mdx` at v1.19.6: "OpenCode respects standard proxy environment variables." |

**Lab (written before any counted run):**
1. Codex: at least one connection bypasses the proxy (75 %); its update check or plugin sync reaches the network
   directly.
2. Claude Code: nothing bypasses the proxy (70 %).
3. Gemini CLI: nothing bypasses the proxy (60 %).
4. Copilot CLI: nothing bypasses the proxy (65 %).
5. opencode: its npm plugin install (15-16 connections to `registry.npmjs.org` in telemetry-off) bypasses the proxy
   at least once (55 %).
6. No tool sends a plain-HTTP request to the proxy (any request other than CONNECT) (80 %).
7. Every tool that bypasses the proxy also asks the guest resolver for that host's name (85 %).

Worth publishing if a tool whose documentation says it respects the variables opens a connection around the proxy.
Prior work, cited as text: openai/codex issue 4242; google-gemini/gemini-cli issue 29182 (a logging CONNECT proxy
with `NODE_USE_ENV_PROXY=1`; it saw `play.googleapis.com`).
