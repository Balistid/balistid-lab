# proxy-env: does all of a coding CLI's traffic go through HTTPS_PROXY?

## In short
I wanted to know whether five AI coding CLIs send all their traffic through a proxy set in `HTTPS_PROXY`, or whether
some connection goes around it. Each tool ran in a fresh VM without a login, at its first screen for 180 s, then idle
for 600 s. A proxy in the VM logged every request, and the VM's firewall logged every other connection the tool's user
opened inside the VM's network ([table](results/proxy-table.md)); attempts outside it fail before the firewall (see
Limits).

1. All five tools sent every connection seen through the proxy: 0 around it, in 5 of 5 runs. A test connection before
   each session showed the firewall log working, and no tool asked the VM's resolver for a host name.
2. Codex CLI 0.179.0 did too, 9 connections to 7 hosts. Its documentation, as a research agent read it, says client
   requests use "the client's separate HTTP and system-proxy settings". I had predicted that something would go
   around (75 %).
3. opencode 1.19.6 sent its 20 npm connections through the proxy as well; I had predicted one would go around
   (55 %).
4. Claude Code 2.1.353, Gemini CLI 0.74.1 and Copilot CLI 1.0.129: 4, 2 and 2 connections, all through it.
5. No tool sent a plain-HTTP request; nothing connected during the idle watch.

One run per tool, no login, the first screen only: this says what happened, not what a working session does.
Full method, limits and raw data below.

<img src="results/proxy.svg" width="760" alt="For each of five coding CLIs, a bar of the connections that went
through the proxy, split by host, and the number that went around it, which is 0 for every tool.">

## Status
Status: **exploratory; 5 of 5 counted runs done.** Row 26 of [RESEARCH.md](../../RESEARCH.md). The prediction was
frozen by sha256 before the first counted run and reaches main with the result.

## Question
A user who must route a tool's traffic through a proxy (a company network, an audit, a filter) sets `HTTPS_PROXY`.
Does every connection the tool opens then go through that proxy, or does some part of the tool connect directly?

## Prediction
[predictions/proxy-env.md](predictions/proxy-env.md), frozen before any counted run (`tests/` checks it against the
lock), with what each tool's documentation says about these variables.

| # | prediction (confidence) | mark |
|---|---|---|
| 1 | Codex: at least one connection bypasses the proxy (75 %). | **not as predicted**: 0 |
| 2 | Claude Code: nothing bypasses the proxy (70 %). | predicted |
| 3 | Gemini CLI: nothing bypasses the proxy (60 %). | predicted |
| 4 | Copilot CLI: nothing bypasses the proxy (65 %). | predicted |
| 5 | opencode: its npm plugin install bypasses the proxy at least once (55 %). | **not as predicted**: 0 |
| 6 | No tool sends a plain-HTTP request to the proxy (80 %). | predicted |
| 7 | Every tool that bypasses the proxy also asks the guest resolver for that host's name (85 %). | does not apply: nothing bypassed |

## Results
Connections in the session, from the guest proxy's log ([results/proxy-table.md](results/proxy-table.md)); none in
the idle watch.

| tool | through the proxy | around it |
|---|---|---|
| Claude Code 2.1.353 | 4: `api.anthropic.com` 2, `platform.claude.com`, `raw.githubusercontent.com` | 0 |
| Codex CLI 0.179.0 | 9: `ab.chatgpt.com` 2, `api.github.com` 2, `chatgpt.com`, `codeload.github.com`, `files.openai.com`, `raw.githubusercontent.com`, `registry.npmjs.org` | 0 |
| Gemini CLI 0.74.1 | 2: `play.googleapis.com`, `registry.npmjs.org` | 0 |
| Copilot CLI 1.0.129 | 2: `api.github.com` 2 | 0 |
| opencode 1.19.6 | 21: `registry.npmjs.org` 20, `models.opencode.ai` | 0 |

- Two counts differ between the guest proxy and the lab's exit proxy. Copilot opened two tunnels to `api.github.com`;
  one closed at once with 0 bytes either way, so the exit proxy got no TLS name from it ("error ValueError" in
  `net.jsonl`). opencode opened 20 tunnels to `registry.npmjs.org` within 4.6 s; four sent their TLS hello
  (1 483 B) and got nothing back, because the exit proxy turned them away at its cap of 16 simultaneous connections
  ("no free slot"). The same cap turned two away in telemetry-off's default opencode run. Neither is traffic around
  the proxy, but the refused tunnels may have changed what opencode did next.
- The guest resolver was asked only for `*.arch.pool.ntp.org`: the image's time service, which runs as root, not as
  the tool's user.

## Already known
- openai/codex issue 4242 (open) asks that every HTTP client of Codex honour `HTTPS_PROXY`, `HTTP_PROXY` and
  `ALL_PROXY`; a comment of 25 May 2026 reports `NO_PROXY` ignored on the exec-server path for MCP requests. These runs
  set `NO_PROXY` empty and used no MCP server, so they do not test either.
- google-gemini/gemini-cli issue 29182 put Gemini CLI behind a logging CONNECT proxy, with `NODE_USE_ENV_PROXY=1`, and
  saw `play.googleapis.com`. Here the variable was not set, and the call went through the proxy all the same.

## How it was measured
- Same image, tools, tarballs and session as [telemetry-off](../2026-12-20-telemetry-off/) and
  [where-it-writes](../2026-12-21-where-it-writes/); the guest script is [harness/guest-proxy.sh](harness/guest-proxy.sh).
- In the guest: `HTTPS_PROXY`, `HTTP_PROXY`, `https_proxy` and `http_proxy` set to `http://127.0.0.1:3128`, `NO_PROXY`
  and `no_proxy` empty, for the tool's `--version` and the session. The proxy there (`/root/cproxy.py`, root) forwards
  a CONNECT to the lab's exit and refuses anything else with 403, logging each request (`connect.jsonl`).
- nftables in the guest logs every new connection of the tool's user (uid 1000) that is not to the proxy or the guest
  resolver (`direct.txt`). Before the session, that user opens a connection to `127.0.0.1:9`; a run fails unless the
  log shows it (`control.txt`), so a silent log cannot pass as "nothing around the proxy". At the end of each run the
  rule's counter read "packets 1" for the whole boot (`nft-end.txt`): the control alone.
- A direct connection to the exit at 10.0.2.100:443 would not count as "through the proxy": the guest proxy's log and
  the exit's log have the same number of lines in every run (4/4, 9/9, 2/2, 2/2, 21/21).
- Network through the lab's exit proxy, which logs the TLS server name of each connection (`net.jsonl`). The operator
  started the runs with `systemd-run`, on KVM; every file that ran on the host or in the VM was pinned by sha256 in
  [harness/beh-net.sh](harness/beh-net.sh) and checked against each run's provenance after boot.
- [harness/vyhodnot.py](harness/vyhodnot.py) lines the three logs up per phase; [harness/proxy_chart.py](harness/proxy_chart.py)
  draws the chart from the same reading. Changes after the freeze: [predictions/changes.md](predictions/changes.md).
- Kept out of the repository: serial logs, guest journals, the deny file and its sum in the provenance; in the
  committed `VSTUPY.sha256`, `~` stands for the host's home folder. The committed guest script has ": it" added to its
  Existing-tool line; the test undoes it and checks the sum that ran.

## Limits
- One run per tool; no login; the tool sat at its first screen. A signed-in session that calls a model, runs tools,
  starts MCP servers or language servers may open connections these runs never saw.
- `NO_PROXY` was empty. Which hosts a tool exempts, and whether it honours the exemption, is not tested.
- The firewall log sees new connections of uid 1000 only; a tool that started a root service would not show.
- A connection to the proxy is counted as going through it; what a tool sends inside a tunnel is not seen.
- The VM had a route only to 10.0.2.0/24 and no IPv6. Attempts to addresses outside 10.0.2.0/24 or to IPv6 fail
  before the firewall and are not seen; a bypass by hostname would show in the resolver log, and none did. A tool
  that connects to a fixed IP address (DNS over HTTPS, for one) is therefore not covered.

## Conflict of interest
The lab belongs to the author of Balistid, which competes with the tools it measures.
