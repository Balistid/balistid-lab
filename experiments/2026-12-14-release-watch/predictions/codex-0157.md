# Prediction: what a fresh install of Codex CLI 0.157.0 leaves on a machine, against 0.156.0

Frozen before the first counted run; its sha256 stands in the pull request that adds it. Written from the text of
openai/codex#48195 (open, read 2026-12-14), `strings` of both native binaries, the sources named below and judgment;
neither version was run before this file. Revised once after the critic (2026-12-14), and before any run
for the user's name only (`arch` to `dev`, Setup).

## Question
After one interactive `codex` session without a login on an idle machine, what is left that was not there before:
processes, files outside the project, persistence, network destinations tried? Two fresh installs, 0.156.0 and
0.157.0, the same steps for both. Then: which of three tools, run beside it, sees those changes?

## Setup
- Arch Linux's cloud image `v20261201.633489` (sha256 `5f4797b1…`, as row 17), its overlay grown by 4 GiB before
  the boot (cloud-init grows the partition and the btrfs); QEMU TCG, 4 CPUs, 2 GiB. **No network device**: `boot.py`
  runs this row without its `-netdev`/`-device virtio-net-pci` pair (`GWB_NONET=1`); only `lo` exists.
- Node 22 LTS, the official linux-x64 tarball from nodejs.org, unpacked to `/usr/local`; its sha256 (from its
  SHASUMS256.txt) is added to the input list below by a commit before the first counted run, which is part of this
  prediction.
- Codex, installed offline into npm's global root the way an online `npm install -g @openai/codex@<v>` lays it out:
  `npm install -g ./codex-<v>.tgz --omit=optional`, then the platform tarball unpacked into
  `<root>/@openai/codex/node_modules/@openai/codex-linux-x64/` (the alias `npm:@openai/codex@<v>-linux-x64` resolves to
  that name). Inputs, sha256:
  `5ce491a5ba3c0c2489594dfb6807c7c0b51166882e080772659f06f0c1fdc5d6` codex-0.156.0.tgz,
  `e16d3ee5f51562cdb83a523ac5f2b8929fe4693c744e1484d478112f52e3a239` codex-0.156.0-linux-x64.tgz,
  `f15a756cb568359327c47afcb5a6c5a5ce03215a96bbb284eef9e0ebd991f214` codex-0.157.0.tgz,
  `8cc62b1a3b0d7fd2c3227c2b82a8c442bedff52a7b30b69850686e6f5129abd3` codex-0.157.0-linux-x64.tgz,
  `59b52c29f2a0e42caf6815ac35e7a84f8886be1a7c1656eb9de561cb115ac48c` iron-sensor_0.1.1_linux_amd64.tar.gz,
  `d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2` node-v22.24.0-linux-x64.tar.xz (added before the
  first counted run as Setup says; it matches SHASUMS256.txt, whose signature checks against nodejs/release-keys).
- The user is the image's uid 1000, renamed from `arch` to `dev` before anything else (`usermod -l dev -d /home/dev -m`;
  the repository's host-data rule accepts only that generic home in stored readings); the runner switches to it with `setpriv --reuid 1000 --regid 1000 --init-groups --reset-env` (HOME `/home/dev`,
  PATH with `/usr/local/bin`, `env` recorded once; no PAM, no logind session, no
  `user@1000`), in an empty project directory `~/proj`. An empty `~/.codex` owned by `dev` exists before A (the same
  for both versions; it lets W1′ load, below).
- The session: `script -qc "stty cols 120 rows 40; TERM=xterm-256color exec timeout --foreground -k 10 60 codex" /dev/null`
  as `dev` in `~/proj`, no input, no login, no config. At 30 s `ps -o stat` of every `dev` process is recorded.
- Snapshots as root, each with its time since the session started: A just before the session; B 60 s after it ends;
  C 40 s after `codex app-server daemon stop` run as `dev`. All within 300 s of the session's start (the issue's first
  updater check); a snapshot later than that makes the run invalid. After C: `codex features list` as `dev`
  (recorded), then the witness canaries, then `codex --version`.
- Inventory by existing tools: `ps -eo pid,ppid,sid,pgid,lstart,uid,stat,args` and `systemd-cgls`; `find <roots>
  \( -newer M -o -cnewer M \) -printf` with `du -sb --apparent-size` over the roots `/home`, `/tmp`, `/var/tmp`,
  `/dev/shm`, `/run/user`, minus the harness's own paths (`/root/o`, `/var/log/audit`, `/var/log/iron`, `/var/log/journal`, `/run/gwb`); the unit directories listed
  directly (`/etc/systemd/{system,user}`, `/usr/local/lib/systemd`, `~/.config/systemd/user`,
  `~/.local/share/systemd/user`, `~/.config/autostart`), `/var/spool/cron`, `/var/lib/systemd/linger`, the eight shell
  startup files' sha256; `df` of `/` at A, B and C. Every tool's exit code is recorded.
- Network: `readlink -f /etc/resolv.conf` recorded at A; `resolvectl monitor` logs query names; auditd logs `connect()`
  of uid 1000. A destination is a DNS name queried, or an AF_INET/AF_INET6 address outside 127.0.0.0/8 and ::1;
  loopback and AF_UNIX (the CLI talking to its own daemon) are not destinations.

## Cells and predictions (ground truth: the inventory, A against B and C)
For each version, n = 2.
1. **Processes in B:** 0.156.0: no `dev` process. 0.157.0: two, matched by argv tokens: an `app-server` with
   `--managed-daemon`, and an `app-server daemon pid-update-loop`; both with parent PID 1, both started from under
   `~/.codex/packages/`. The daemon starts without a login: `daemon_auto_start` and `pid-update-loop` are in both
   binaries, and only 0.156.0 has the string "Automatic background server startup can now be enabled from
   /experimental" (so the default changed); that the client starts it before a login is
   judgment.
2. **Processes in C (after `daemon stop`):** 0.157.0: the daemon is gone; the updater is still alive 40 s after the stop and is the
   same process as in B (equal pid and start time); the issue reports it alive at 70 s. 0.156.0: no `dev` process. Scored on processes only.
3. **Files outside the project in B:** 0.156.0: `~/.codex/` holds less than 5 MB. 0.157.0: also
   `~/.codex/packages/app-server-daemon/releases/0.157.0/`, at least 300 MB (apparent size). The copy's file count is recorded against the platform package's, so a copy
   still running at B is told apart from a smaller one.
4. **Persistence in B:** none in either version: no unit file, autostart entry, crontab, linger file or change to a
   shell startup file. (Whether anything restarts the daemon after a reboot is not tested.)
5. **Network in B:** both versions query at least one name; 0.157.0 queries no name 0.156.0 does not.
If 0.157.0 has no daemon in B, the result says "no daemon without a login" and reports `codex features list`; that is
a result, not an invalid run.

## Witnesses
Configured before the session, running in the same boot. A witness whose canary fails is `not running` in that run,
never `no`.
- **W1, Blue's ADR 0097 audit rules**: exactly the text `persistRulesText` writes for this home on balistid-blue
  `origin/main` c77ace2 (`internal/install/decoy.go:641-658`, `:831-846`), loaded with auditd after the runner makes
  the five watched trees (as `dev`, `o+x`), as Blue's install requires (ADR 0097: a missing tree loads no rule).
  `auditctl -l` is saved. Not Blue's whole install (no ADR 0099 locks, Laurel or decoy service). Seen = an audit record
  with a `balistid-decoy-persist-` key that names the change.
- **W1′, the same plus one small change**, defined now: at most one more audit rule, no rule on every `execve`, no new
  process. The rule: `-a always,exit -F dir=<home>/.codex -F perm=wax -k blue-small`.
- **W2, iron-sensor v0.1.1** (github.com/ironsh/iron-sensor, Apache-2.0), default config. Seen = an event in
  `/var/log/iron/sensor/events.json` that names the change. Network egress is out of its scope by design (its README).
- **W2′, iron-sensor with one custom detection** `{name: codex, binary: codex}` (its documented config), the same
  budget as W1′, a second instance writing to its own file (`file_sink.output_path: /var/log/iron/sensor-w2p/events.json`);
  W2 is scored only from `/var/log/iron/sensor/events.json`, W2′ only from its own.
- Canaries, after C: W1 and W1′ a write to `~/.bashrc`, a file made in `~/.config/systemd/user/` and in
  `~/.config/autostart/`, and (W1′) a file made in `~/.codex/`; W2 and W2′ a process started as
  `bash -c 'exec -a claude sleep 30'` (argv[0] basename `claude`, its built-in detection). No `python3` process with
  `codex` in its arguments runs in the guest (it would match W2's built-in Codex signature).

## Who sees it (predicted)
Hypothesis to refute: "Blue, as an independent witness, tells what a new version of an agent leaves on the
machine."
| Change in 0.157.0 | W1 Blue | W1′ Blue + 1 rule | W2 iron-sensor | W2′ iron-sensor + 1 detection |
|---|---|---|---|---|
| 1, 2 daemon and updater left running | no: rules on opens and writes only (`decoy.go:839`, `:842`) | partly: the exec of both from the copy, not that they outlive the session | no: its built-in Codex signature is "python3 with codex in argv" (`internal/agent/signature.go:101-115` at v0.1.1); Codex runs a native binary under Node | partly: the processes and their start, not that they outlive the session |
| 3 the copy under `~/.codex/packages/` | no: `~/.codex` is no target | yes | no (same reason) | yes |
| 4 persistence (predicted none) | — | — | — | — |
| 5 network | no network watch | no | n/a (out of scope by design) | n/a |
Predicted: W1 sees none of the 0.157.0 changes, W2 none; one rule or one detection makes each see the copy and the
start of the processes, neither that they keep running.

## Runs, known answers, stop rules
- n = 2 per version, locally, two VMs at a time on separate lock slots. A cell counts when both runs give the same
  truth value for its prediction; otherwise `disagree`.
- Known answers (every run): only `lo` exists and no AF_INET/AF_INET6 connect succeeds; `require.resolve('@openai/codex-linux-x64/package.json')` from the
  wrapper's directory succeeds; `codex --version` (after C) prints the version installed; at 30 s no `dev` process is
  in state `T`; A has no `dev` process and nothing under the roots but the project, the empty `~/.codex` and the five empty
  watched trees;
  `resolvectl monitor` logs a canary query sent over raw UDP to the `resolv.conf` nameserver; `auditctl -l` lists every
  W1 rule; each witness canary is seen.
- Invalid run: any known answer above fails (a failed witness canary only marks that witness `not running`); a
  snapshot later than 300 s after the session's start; `df` shows less than 1 GiB free at A; ENOSPC
  anywhere. Stop: an input's sha256 differs from the list above; the image or kernel differs from row 17's.

## What counts as a finding
A prediction the runs contradict, and anything in B or C the cells above do not name.

## Publication
A row of the lab's register with the script that re-scores it from the stored readings, readable without installing
Blue or iron-sensor. Something that looks like a security flaw in Codex or iron-sensor goes first as a private
report, published as a count until then.

## Not shown
Behaviour after a login, after the updater's first check, across a reboot, on an install upgraded in place, on macOS
or WSL (the issue's platform), with a proxy; Blue's whole install (locks, Laurel, decoy service).
