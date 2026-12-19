# codex-daemon: what does Codex CLI's background daemon do on a machine?

## In short
I wanted to see what Codex CLI's background daemon actually does once it runs. Codex 0.179.0, a fresh VM, no login.

1. Signed out, Codex never starts the daemon by itself. The code skips it when there is no login
   (`codex-rs/tui/src/startup_orchestration.rs`, rust-v0.179.0, lines 712–752). 0.157.0 still started it.
2. `codex app-server daemon start` starts it anyway, no login needed. It copies the whole platform package first:
   433 MB under `~/.codex/packages/app-server-daemon/releases/`, 458 MB in `~/.codex` all together.
3. Its command line has `--analytics-default-enabled` in it.
4. Sitting idle it took about 168 MB of RAM and about 0.2 % of one (emulated) CPU core.
5. It called `ab.chatgpt.com` every 5 minutes or so, even signed out. That stopped with `daemon stop`.
6. The updater did not stop with `daemon stop`. It was still running 10 minutes later.

What the daemon did, by minute after `daemon start` (one run, 12 minutes):

| minute | where it connected | data down |
|---|---|---|
| 0 | api.github.com, codeload.github.com | 12 kB |
| 1 | ab.chatgpt.com (2 connections) | 14 kB |
| 5 | ab.chatgpt.com (2), chatgpt.com, releases.openai.com (2) | 14 + 6 + 115 kB |
| 10 | ab.chatgpt.com (2) | 11 kB |
| 11.6 | `daemon stop` | |
| 12–22 | nothing (the updater kept running) | 0 |

One VM, one short run, no login, and I only saw host names and byte counts, not what was sent.
Full method, limits and raw data below.

Status: **exploratory; short test cdw-test1 done, long run cdw-run1 to be added.** Row 23 of
[RESEARCH.md](../../RESEARCH.md). Exploratory because the prediction was frozen by sha256 before the first run but
reached main only with the result (ENGINEERING.md rule 2). Cells marked ⟨run1⟩ are filled from `harness/secti.py`'s
output on cdw-run1, never by hand.

## Question
What does Codex CLI 0.179.0's background daemon do in a fresh VM without a login: which hosts it talks to (names and
bytes; no TLS decryption), how often it checks for and downloads updates, what it writes, its CPU and memory over time,
and what survives `codex app-server daemon stop`? Asked for in openai/codex#48195 (open, 199 👍, 20 comments, no
maintainer reply on 18 Dec 2026).

## Finding 1: without a login, 0.179.0 starts no daemon by itself
In rust-v0.179.0, `codex-rs/tui/src/startup_orchestration.rs` lines 712–752: when a setup wizard is possible and
`load_auth` returns nothing (not signed in), the launch sets `daemon_exclusion = "GCP sign-in"` and uses the embedded
server. The wizards `gcp_setup_wizard` and `gateway_setup_wizard` are `Stage::Stable, default_enabled: true`
(`codex-rs/features/src/lib.rs` lines 2655–2665), so for a signed-out user with the OpenAI provider this always
applies. In rust-v0.157.0 (same file, lines 494–519) only the Bedrock wizard excluded the daemon, and it was
`UnderDevelopment, default_enabled: false`. Observed: in pilot cdw-pilot2 (18 Dec) a 180-second session stopped at
the sign-in screen, no daemon process ran in the 4.3 hours of 10-second samples, and `codex app-server daemon stop` reported `notRunning`. In
which release between 0.157.0 and 0.179.0 this changed was not bisected.

So the daemon is started by hand with the documented `codex app-server daemon start` (`codex-rs/cli/src/main.rs`
lines 672–673 and 1490–1536; no sign-in check). This measures a running daemon without a login; for a signed-in user
it starts on its own, and its network behaviour may differ.

## Prediction (frozen before the first run)
[predictions/row-prediction.md](predictions/row-prediction.md), unchanged since it was frozen on 18 Dec 2026
(sha256 842c1eb2b9d353b1e17aabfade1d34b1472cc9f299ca409df34b532ee7e15b4b); it still calls itself row 22, the number
it had as a draft, and so does `secti.py`'s output. The vague words are fixed in
`harness/secti.py`'s docstring before the counted run: "about 5 minutes" = a name's first contact 3 to 8 min after
`daemon start`; "about every hour" = the median gap between that name's contacts is 45 to 75 min (connections to one
name within a minute are one contact).

## Result of the short test (cdw-test1, 19 Dec, n = 1, 11.6 min of a running daemon)
Times are after `codex app-server daemon start`.
- `daemon start` returned `"status":"started"` with the daemon's pid (`results/cdw-test1/out/o/daemon-start.txt`), and
  the first 10-second sample after the command, 7.5 s later, shows the process. It runs a copy of the platform
  package: in the last file inventory before the stop, `~/.codex` holds 458 MB and the copy under
  `~/.codex/packages/app-server-daemon/releases/` 433 MB (10^6 bytes, apparent sizes from the inventory).
- The daemon process is `…/releases/0.179.0-x86_64-unknown-linux-musl/bin/codex app-server --listen unix://
  --analytics-default-enabled …` (process samples).
- Memory: RSS median 168 MB (163 to 170). CPU: 0.18 % of one core on average (emulated, see Limits).
- Scored against the prediction by `secti.py` (`results/cdw-test1-secti.md`): start and the updater outliving
  `daemon stop` as predicted, 5 hosts all in the predicted groups as predicted, RSS (168 MB, predicted 60 to 150)
  **not as predicted**, and the update timing **not as predicted**: in 12 minutes the only name with three contacts is
  `ab.chatgpt.com`, every 4.5 min; an hourly check cannot show in so short a test. No newer release: not testable.
- Network (proxy log, connections that started after `daemon start`):

  | name | connections | bytes down | bytes up | when |
  |---|---|---|---|---|
  | api.github.com | 1 | 8 905 | 2 511 | at the start, with `daemon start` |
  | codeload.github.com | 1 | 3 568 | 1 977 | at the start, with `daemon start` |
  | ab.chatgpt.com | 6 | 40 136 | 26 175 | two at a time at +1, +5 and +10 min |
  | chatgpt.com | 1 | 5 959 | 1 762 | +5 min |
  | releases.openai.com | 2 | 114 627 | 3 774 | +5 min 13 s |

  `ab.chatgpt.com` was contacted about every 5 minutes without a login; after `daemon stop` there was no more of it.
  `releases.openai.com` at +5 min matches #48195's "checks for updates 5 minutes after start".
- After `codex app-server daemon stop` the updater (`codex app-server daemon pid-update-loop`) kept running for the
  10 minutes watched; it made no connection in that time.
- The 10 DNS queries after the stop were the VM's own time sync (`*.arch.pool.ntp.org`), not Codex.

## Result of the long run (cdw-run1, 19 Dec, n = 1, ⟨run1: hours⟩ h of a running daemon)
| claim (row ⟨23⟩) | observed in 1 run | result |
|---|---|---|
| daemon and updater start without a login and outlive the session (started by `daemon start`) | ⟨run1⟩ | ⟨run1⟩ |
| first update check at about 5 min, then about hourly | ⟨run1⟩ | ⟨run1⟩ |
| 2 to 6 distinct names, all in the four groups | ⟨run1⟩ | ⟨run1⟩ |
| a newer release is downloaded and copied again (≥ 300 MB) and the old copy stays | ⟨run1⟩ | ⟨run1⟩ |
| idle daemon: CPU under 1 % of one core, RSS 60 to 150 MB | ⟨run1⟩ | ⟨run1⟩ |
| after `daemon stop` the updater keeps running | ⟨run1⟩ | ⟨run1⟩ |

Downloaded through the proxy from `daemon start` on: ⟨run1⟩. Worth publishing (the row's triggers): ⟨run1⟩.
Hosts per hour and which process opened each connection (`ss -p` in the samples): ⟨run1⟩.

Recompute: `python3 -I harness/secti.py results/cdw-test1` prints [results/cdw-test1-secti.md](results/cdw-test1-secti.md)
(the tests check it); cdw-run1 likewise once stored. Stored per run: the proxy log, the process samples, the DNS log,
the times, the last file inventory before the stop and Codex's own status outputs; not the VM's journal, nothing of
the host.

## How it was measured
- One VM (Arch cloud image, QEMU TCG, row 17's `boot.py` with an opt-in `GWB_FWD` + `GWB_DENY`). The guest's only way
  out is one QEMU `guestfwd` rule, `10.0.2.100:443` → `harness/proxy.py`, with `restrict=on` kept. The proxy needs a
  TLS ClientHello with a plain DNS name, resolves it on the host, refuses unless every answer is a public address
  outside the host's own networks and public address, and forwards the bytes unread and undecrypted (it does not
  check that what follows the ClientHello is TLS). Limits: 5 GiB in total, 16 connections, 30 s stall, 2 h each.
  Isolation reviewed by Codex before any run (FAIL with 2 HIGH, 2 MED, 1 LOW; all fixed with tests; one LOW left
  by decision).
- In the guest: install from pinned tarballs (`codex-0.179.0.tgz` 5d4c9499…, `codex-0.179.0-linux-x64.tgz`
  d30846a4…, both checked against npm's sha512; Node 22.24.0 as in row 19), one 180 s session without a login,
  `codex app-server daemon start`, a liveness check (the run fails loudly if the daemon is not up within 5 min), a
  sampler every 10 s (processes, CPU, RSS, sockets), the home's files every 5 min, one status line a minute on the
  serial console, `daemon stop` 10 min before the end. A resolver in the guest answers every name with 10.0.2.100
  and logs it.

## Limits
- n = 1, one version (0.179.0), one image, one day; every number is "observed in 1 run".
- No login, and the daemon started by hand: a signed-in user's daemon starts by itself and may behave differently.
- QEMU TCG, no KVM: CPU figures are inside an emulated guest.
- Network metadata only: names, addresses, byte counts; what is sent is unknown. TCP port 443 and IPv4 only; UDP
  (QUIC) and other ports cannot leave and show up only in the guest's socket samples and DNS log.
- 13:20 to 22:15, not 24 h (the Lab's rule: no VM after 22:30).
- Method changes after the prediction was frozen (the prediction itself did not change): a small proxy instead of
  nginx (nginx cannot refuse a private address after resolving), no port 80, a resolver of our own in the guest,
  socket samples instead of firewall logs, 13:20 to 22:15 instead of 24 h, the manual `daemon start` (Finding 1), and,
  after cdw-test1 and before cdw-run1, how `secti.py` recognises 0.179.0's daemon process (`app-server --listen`),
  reads a release's version without its target triple, and counts connections to one name within a minute as one
  contact. Files: `harness/guest-cdw.sh` (in the guest), `harness/proxy.py` and `harness/boot-fwd.patch` (on the host;
  the patch is the opt-in for row 17's `boot.py`), `harness/secti.py` (scoring), `harness/stahni_vstupy.py` (fetches
  and checks the pinned inputs).
- What ran, by sha256. cdw-test1 (its `provenance.txt`): guest script v2,
  bdbdd81bad98efe49151a104b7dc231a6169adde8c3083920f4c109ccd0b341c, which differs from `harness/guest-cdw.sh` in two
  more places than the header: its sampler kept the first 5 arguments of a command line (`[:5]`, now `[:12]`) and ran
  `ss -tunaH` (now `ss -tunapH`), so cdw-test1's samples name no process per connection. cdw-run1: guest script
  0a40ae90dd0703dc636c5f5ce2c3d8bff462ab9e28f8881f8577281f1d585e7c. Both: `proxy.py`
  22c2dce4bd3a5be4bfbf858f2fd995fe2d78e8681a80617c64e5720fc50f250d; scored with `secti.py`
  815e6ffde85ba2ff1048f5aea9e03426634397e4790f9491425153d3bdfc32f9. The copies here add only the "Existing tool:"
  comment the repository asks for (one line; in `guest-cdw.sh` a colon in the existing one).
- `secti.py`'s docstring names `RESEARCH-radek.md` and `ZAMEK.sha256`, the lab's working files outside this
  repository: the first is `predictions/row-prediction.md` here, byte for byte; the second held its sha256, given above.

## Security findings (ENGINEERING.md V8)
Anything that looks like a vulnerability goes first to OpenAI through openai/codex's SECURITY.md, not into this write-up.

## Conflict of interest (ENGINEERING.md V9)
The Lab belongs to the author of Balistid, a security project for computers that run coding agents, which watches
what agents like Codex leave on a machine; its author gains from measurements that people notice, so the Lab is not a
neutral party.
