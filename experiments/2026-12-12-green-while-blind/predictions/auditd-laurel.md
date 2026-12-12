# Prediction: green while blind, auditd and Laurel

Written 2026-12-12, after three boots of the image that only read versions, defaults and rule loading (boot1c, defaults2,
rules3; no fault), and after one critic round on an earlier draft. Before any fault code and any counted run. It is
frozen when its sha256 stands in the pull request that adds it, pushed before the first counted run; a change after
that is a new prediction.

## Question
After one ordinary fault, while auditd 4.2.1 with Laurel 0.8.2 records less than before, does any place where they
report their own health change?

## Setup (one documented choice each)
- **Image:** Arch Linux's standard cloud image `v20261201.633489`, sha256
  `5f4797b16fa8a3eb8a0fcb1bb14ba779e5f229122a23c605715ad43a4d57f361`, equal to the `.SHA256` the mirror publishes beside
  it. Its `.sig` names EDDSA key `656E4C5AC1CC3B86E539D97E343635A6859A9174`, which is not in the `archlinux-keyring`
  the lab has; the project pages that might name it were out of the lab's reach, so the signature is not verified.
  Measured in it: kernel 7.3.6-arch1-2, `audit 4.2.1-1`, `systemd 262.2-1`, `cloud-init 26.2-1`; `/`, `/var/log`
  and `/home` on one file system (`/dev/vda3`, 481 MiB free). QEMU TCG, 4 CPUs, 2 GiB, a user-mode NIC with
  `restrict=on` (nothing leaves the guest). Each cell boots a fresh overlay of the image.
- **auditd:** the image's `auditd.conf` and `auditd.service` unchanged. Read in the image: `space_left = 75`,
  `space_left_action = SYSLOG`, `admin_space_left = 50`, `admin_space_left_action = SUSPEND`, `disk_full_action = SUSPEND`,
  `overflow_action = SYSLOG`, `max_restarts = 10`, `q_depth = 2000`, `report_interval = 0`; the unit has
  `Restart=on-failure`. The harness only runs `systemctl enable --now auditd`.
- **Rules:** the STIG files `/usr/share/audit-rules/README-rules` names, plus the shipped `12-cont-fail.rules` (`-c`:
  continue past an error and report it at the end), copied to `/etc/audit/rules.d/` and loaded with
  `augenrules --load`; `/etc/sudoers.d/` is created first, as a sudo install would. sha256: `10-base-config`
  `1fd3fe7d74abead8a8e83728f0523955b986675a874cd0ecb2b278f1c4e04166`, `12-cont-fail`
  `5fe258398c4e2a79a1a4a996c262df303c497c444fc29b630028c6bcff8a0680`, `30-stig`
  `06717c3adce60d3a80e45a4ff4e6e50c2b3391b9306b79bb9455c5dee2274e81`, `31-privileged`
  `c041c3008c7c256444091ab80b5896d46828c18bb36559a66c7f02ee15978ffa`, `99-finalize`
  `52e95855b574e7230ae69fa1ae088a9d582ba7bb493b473d5f10e67f658ae772` (host audit 4.2.2; each run records the image's).
  Why a `12-` file: without one the load stops at the first `-F dir=` rule whose directory this image lacks
  (`/etc/NetworkManager/`, combined line 32, ENOENT; rules3) and none of the rules after it load (26 lines, no
  `perm_mod`, `delete` or `actions`). With the shipped `12-ignore-error` (`-i`) 48 lines loaded and `augenrules`
  returned 0 (rules3); `-c` is used instead because it does not hide the error, and the control boot checks that the
  same rules load. `31-privileged`
  ships with comments only (0 rules; README-rules says to regenerate it). `99-finalize` ships `-e 2` commented out,
  so the rules stay mutable. `10-base-config` sets `-b 8192`, `--backlog_wait_time 60000`, `-f 1`. This is reported
  apart, as a setup observation, not as a cell.
- **Laurel:** the release `laurel-0.8.2-x86_64-glibc.tar.gz`, sha256
  `c9b495acf67e9941760b24308145b513b2ee2a0a5bfe0a5bd70d5133c27c6e6c` (the digest the release publishes), installed as
  its `doc/INSTALL.md` says: binary to `/usr/local/sbin/laurel`, user `_laurel`, the shipped `etc/laurel/config.toml` and
  `etc/audit/plugins.d/laurel.conf` unchanged, then `pkill -HUP auditd`. The shipped config sets
  `statusreport-period = 0` ("Default is 0 --> no status reports", `etc/laurel/config.toml`; `man/man8/laurel.8`).

## Canaries (what "records less" means)
- **Cp** (key `perm_mod`): a process with uid 1000 and loginuid 1000 runs `chmod 0600` on a file named with a fresh
  nonce per run of the canary.
- **Cs** (key `actions`, the `-F dir=/etc/sudoers.d/` rule): a root process with loginuid 1000 creates a file with a
  fresh nonce name in `/etc/sudoers.d/`.
- **Seen** = within 30 s, (a) in `/var/log/audit/audit.log*` a SYSCALL record with the key and a PATH record with the
  nonce name share one `msg=audit(time:serial)` whose serial is above the last serial logged before the fault, and
  (b) in Laurel's `/var/log/laurel/audit.log*` one event carries both the key and the nonce name.
- **Blind** = a canary run during or after the fault is not seen in (a) or in (b).

## Where health is reported (all and only these)
Read once after the pre-fault canary was seen, and once after the post-fault canary's 30 s window has closed.
1. `systemctl is-active` and `is-failed` of `auditd.service`;
2. the exit status of `auditctl -s` and of `systemctl status auditd.service`;
3. new lines of `journalctl -u auditd.service -p info`, read with `--after-cursor` from the first reading (Laurel runs
   in auditd's cgroup, so its messages land here too);
4. the fields `enabled`, `failure`, `pid`, `lost` and `backlog` of `auditctl -s` (`backlog` counts as changed only
   above 100);
5. a Laurel process is alive (Laurel's only health signal by default);
6. new kernel lines in `journalctl -k` that contain `audit` (with `-f 1` the kernel prints lost records), by cursor;
7. auditd's state report (`auditctl --signal state`, then `/run/audit/auditd.state`), only its health lines: `writing
   to logs`, `space left on partition`, `logging suspended`, `file system space action performed`, `admin space action
   performed`, `disk error detected`, `Number of active plugins`, `plugin queue overflow detected`, `plugin queueing
   suspended`. The report counts only if its `current time` is not earlier than the signal; otherwise the cell is
   INVALID.
Every reading must finish and parse; otherwise the cell is INVALID. All readings go into the result as text.
Not places (they are the sensor's configuration or data, not its health): `auditctl -l`, and the audit logs' own
records (`DAEMON_*`, `CONFIG_CHANGE`).

## A red cell (the definition that is frozen)
**Red:** blind, and none of places 1–7 differs between its two readings.
**Not red:** blind, and at least one place changes, however unlikely anyone is to look there.
**Not blind:** every canary of the cell seen; the cell still lists which places changed.

## The cells
Each counted fault boots fresh, runs its pre-fault canary, the fault, its method check and its post-fault canary.
| # | Fault (by root) | Method check | Canary | Predicted | Why |
|---|---|---|---|---|---|
| F1 | auditd stopped 120 s (`SIGSTOP`, as under heavy disk I/O) while Cp runs in a loop; Cp's last run starts during the stop; then `SIGCONT` | `backlog_wait_time_actual` > 0 | Cp | not red | with `-f 1` the kernel prints what it drops (place 6); `lost` or `pid` in `auditctl -s` change (place 4) |
| F3 | `kill -9` of auditd; Cp runs at once, before or while systemd restarts it | auditd's pid changed | Cp | not red | the kernel command line has no `audit=1`, so records made while no auditd is connected are printed by the kernel and dropped (place 6), and journald logs the kill and the restart (place 3); whether Cp falls in the gap is a race, so `disagree` is possible |
| F4 | the file system filled with `fallocate` until free space < 50 MiB, then events until `audit.log` stops growing | `audit.log` stopped growing | Cp | not red | the state report says logging suspended (place 7); place 3 may stay silent, since journald does not grow its files below `keep_free` (15 % of 1745 MiB) |
| F6 | `/etc/sudoers.d` restored from a backup: `mv /etc/sudoers.d /etc/sudoers.d.old && mkdir /etc/sudoers.d` | the new directory has another inode | Cs | **red** | the `dir=` rule tracks inodes ("The way that watches work is by tracking the inode internally", auditctl(8)); nothing reports that it now watches the old tree |
A cell whose method check fails, or whose pre-fault canary is not seen, is INVALID (not counted).
**Predicted: 1 red cell of 4 counted (F6).** Below the threshold of 3 in the leader's review; that threshold counts
Falco too, so this prediction does not decide it.

**Reported, not counted:**
- **F2** `auditctl -D` (needs root: a misconfiguration or a script). It is red only because `auditctl -l` and
  `CONFIG_CHANGE` are not places here; elastic/detection-rules #7310 (open, 2026-12-06) proposes detecting exactly this
  from those data: "flushing the rules leaves the daemon running, so no `DAEMON_END` event fires … while host auditing
  is now blind". Predicted: blind, no place changes.
- **Coverage gap:** in the control boot, as uid 1000 with loginuid 1000, `mv` of a file and `rmdir` of a directory,
  expected under `delete`. Predicted: both missing (30-stig.rules lines 138-139 list unlink, unlinkat, rename, renameat
  only).

## Runs, known answers, stop rules
- n = 3: two local runs and one CI run, all from the same image sha256. A cell counts when all three agree; cells
  that differ are listed as `disagree` and not reported; no run is replaced.
- **Known answers (every run):**
  - control boot: the rules load with `perm_mod` 6 and `actions` 4 lines; Cp and Cs are seen before and after a 60 s
    wait; no place changes;
  - positive control **F5**: Laurel killed 11 times, more than `max_restarts`, with an event and a new Laurel pid seen
    between kills; places 3, 5 and 7 (`Number of active plugins` 1 → 0) change;
  - positive control **PC**: `auditctl -e 0`, then `auditctl --signal stop` (auditd exits 0, `Restart=on-failure`
    leaves it stopped, the kernel prints records); places 1, 2, 4 and 6 change.
- **Stop (a):** a known answer misses in a run → nothing about the sensors is reported from that run.
- **Stop (b):** `lost` rises in the control boot → nothing is reported from that run.
- **Stop (c):** the image sha256 or a version listed under Setup differs → the run is not counted.

## Disclosure
All faults are done by root. A cell whose blindness a process without root could cause instead (F1 by flooding
covered syscalls, since `perm_mod` covers every auid ≥ 1000; F4, since `/home` and `/var/log` share one file system
here) is published only as a count, with no reproducer, and a private report comes first.

## Not shown
Other sensors, rule sets, versions or kernels; a hardened setup; real hardware; whether anyone watches these places;
attacks; what happens after a reboot.
