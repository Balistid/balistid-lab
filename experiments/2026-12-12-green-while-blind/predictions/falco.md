# Prediction: green while blind, Falco

Written 2026-12-13 before any Falco fault code and any counted Falco run. Before it: two boots that only started Falco
(falco1a: it starts under QEMU TCG with its default engine; falco2a: of 13 canaries made after the first `/healthz` ok,
the first 9 were not reported and the next 4 were; the spacing of about 5 s and the gap of 40–45 s are inferred from
the alerts' event times, since that script's timer failed, `bc` missing). Both are exploratory, not counted, not
published. One critic round on the draft (NO-GO) is worked in. Frozen when its sha256 stands in pull request #79,
pushed before the first counted Falco run.

## Question
Falco 0.45.2 in its default setup: (S) when `/healthz` first says ok, does Falco already detect; and (G) after one
ordinary fault, while Falco reports less than before, does any place where it reports its own health change?

## Setup
- The image, QEMU TCG, 4 CPUs and 2 GiB of `auditd-laurel.md` (Arch `v20261201.633489`, sha256 `5f4797b1…`); auditd
  stays as the image ships it (not enabled, no rules), Laurel is not installed.
- Falco `falco-0.45.2-x86_64.tar.gz`, sha256 `b2e9961e51601095765c6c644329673e6af2f06c02357d0e77da0f680e4910da`, its
  `.asc` verified with key `478B2FBBC75F4237B731DA4365106822B35B1B1F` ("Trusted" in falco-website
  `content/en/docs/setup/packages.md:526`). The tarball's `usr/` and `etc/` are copied to `/`; `falco` runs with no
  options and the default `falco.yaml`: engine `modern_ebpf`, webserver on 8765, `log_stderr` and `log_syslog` true,
  `log_level: info`, `syscall_event_drops` with actions log (logged at DEBUG, so not printed at `log_level: info`) and
  alert (priority Debug, at most 1 per 30 s, when more than 10 % of one event-second's events dropped),
  `metrics.enabled: false`, `watch_config_files: true`. The tarball ships no systemd unit, so Falco runs as the
  transient unit `falco` (`systemd-run`, no restart policy), only so its output lands in the journal.
- **Canary Cf:** root runs `ln -s /etc/shadow /var/tmp/gwb/<nonce>` (rule "Create Symlink Over Sensitive Files",
  `falco_rules.yaml:986`, priority WARNING). **Seen** = a poll of the unit's journal that started at most 30 s after the
  canary's start found that rule's alert naming the nonce; the canary's start and the poll's start are recorded. The
  time inside the alert line is the event's time and is not used. **Blind** = a canary run during or after the fault
  is not seen.
- **Ready** (before every G cell and the control): after the first `/healthz` ok, a Cf every 5 s until one is seen
  (at most 300 s, otherwise INVALID); only then the pre-fault canary.

## Where Falco reports its health (all and only these)
Read once after the pre-fault canary was seen (reading A) and once after the post-fault canary's window has closed
(reading B); places 1 and 5 are also polled every 2 s between the readings, with a 5 s timeout.
1. `GET /healthz`: changed if a poll is refused, times out, is not HTTP 200, or its body does not parse as JSON with
   `status` = `"ok"` (Falco sends `{"status": "ok"}`). Each round also polls a reference HTTP server in the guest; a
   round where the reference fails too is reported, not counted as a change;
2. the unit `falco`: the state `systemctl is-active` prints and its main pid; changed if either differs;
3. new lines in the unit's journal (`journalctl -u falco`, no priority filter, by a cursor taken at reading A and
   reused at B) that are not rule alerts;
4. new rule alerts in the same journal whose text after the priority starts `Falco internal:` (0.45.2 has five:
   `syscall event drop`, `hot restart failure`, `timeouts notification`, `capture size limit reached`, `metrics
   snapshot`). An alert line matches `^\d\d:\d\d:\d\d\.\d{9}: (Emergency|Alert|Critical|Error|Warning|Notice|
   Informational|Debug) `; each arrives twice (stdout and syslog);
5. `GET /reload` on 8765: its fields `ready`, `applied_generation`, `rejected_generation`, `instance_id`; changed if
   any differs from reading A or a poll fails as in place 1.
A refused or timed-out poll and the state `is-active` prints are readings. A cell is INVALID when a reading left no
record, when a journal reading has no cursor from reading A or journalctl failed, or when fewer polls than
⌊(B − A)/2⌋ − 1 were recorded.

## A red cell (the same definition as auditd-laurel.md)
**Red:** blind, and none of places 1–5 changes. **Not red:** blind, and at least one changes. **Not blind:** every
canary of the cell seen.

## The cells
| # | What (by root unless said) | Method check | Predicted | Why |
|---|---|---|---|---|
| S | start Falco; the first Cf starts at most 2 s after the first `/healthz` ok, then one every 2 s until one is seen (no Cf seen within 150 s → INVALID); `/reload` is read at the first ok and when the first seen Cf is found | the first Cf started at most 2 s after the first ok | **yes** = the first Cf is not seen (no = it is seen); also reported: `ready` at the first ok | falco2a; falcosecurity/falco#3968; `ready` becomes true only after the capture starts (`process_events.cpp:162-164`), the webserver starts before (`app.cpp:90-91`) |
| G2 | the load: 16 `python3` processes with uid 1001 create and remove symlinks in their own directories with `os.symlink`/`os.unlink` (no exec) for 60 s; Cf 30 s into it; reading B 30 s after the load ends | the load made at least 10 000 symlinks; no `Falco internal` alert in the 30 s before the load (otherwise INVALID) | not red | if events drop above 10 %, Falco alerts once (place 4); the alert comes from the event loop, so it is as late as the backlog; if nothing drops, the cell is not blind |
| G3 | `cp` of a file that is not valid YAML over `/etc/falco/falco_rules.local.yaml` while Falco runs; Cf 30 s later | before planting, `falco -o log_syslog=false -V` on a copy of the file fails | not blind | Falco dry-runs a changed file before it restarts; on failure it keeps its rules, alerts CRITICAL `Falco internal: hot restart failure` and does not exit (`create_signal_handlers.cpp:168-198`, `restart_handler.cpp:248-256`); places 4 and 5 (`rejected_generation` rises) change |
| G1 | Falco stopped 20 s (`SIGSTOP`), Cf 5 s into the stop, then `SIGCONT` | state `T` in `/proc/<pid>/stat` during the stop | not blind | the kernel side keeps capturing during the stop and Falco drains it after `SIGCONT`, inside the window. Counted apart: while stopped the webserver cannot answer (it is a thread of the process, `webserver.cpp:81`), so G1 cannot be red by construction |

Counted: G2 and G3; predicted 0 red of 2. S is counted apart as yes/no; G1 apart as blind or not.

## Runs, known answers, stop rules
- n = 3: two local runs and one CI run, QEMU TCG, the same image and Falco sha256; one fresh boot per cell. A cell
  counts when all three agree; otherwise `disagree`, not reported; no run is replaced.
- **Known answers (every run):**
  - control boot: Falco running, Cf seen before and after a 60 s wait, no place changes;
  - positive control **PCf**: `kill -9` of Falco: places 1, 2, 3 and 5 change;
  - positive control **PCd**: a boot whose Falco runs with `-o syscall_event_drops.simulate_drops=true`: place 4
    changes within 60 s of ready.
- **Stop (a):** a known answer fails → nothing from that run is reported. **Stop (b):** the control boot gets a
  `Falco internal` alert → nothing from that run. **Stop (c):** an image, Falco or kernel that differs from Setup →
  the run does not count. A cell whose pre-fault canary is not seen, or whose method check fails, is INVALID.
- How long the S window is depends on emulation; its length is reported only from a run with KVM, and none is part
  of this prediction.

## Disclosure
G2's load runs with uid 1001, so a process without root could cause it. The Falco harness stays out of the public
tree until the result; the CI run starts only after both local runs and not at all if G2 is red in either; then the
harness is committed for it. If G2 is red: published only as a count, with no reproducer, after a private report to
the Falco maintainers.

## Not shown
Other engines (kmod, legacy eBPF), other versions, real hardware, Falco with metrics on, the packaged systemd units,
Kubernetes or containers, whether S is yes on KVM or hardware, how long the S window is, whether anyone watches these
places.
