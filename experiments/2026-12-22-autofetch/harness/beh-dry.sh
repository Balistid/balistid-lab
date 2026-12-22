#!/bin/bash
# Existing tool: systemd-run (https://systemd.io): it starts a unit, but does not check the locks or order the runs.
# autofetch, offline dry runs (no network device, not counted) on the installed harness: does each cell install, do
# the controls show, does the tool run in the session and at the restart, are the manifests written? They are also
# the offline baseline: a new file a dry run shows was not downloaded. One boot at a time on heavy lock 1 only (leader, 21 Dec
# 20:00; through flock -E 200 -w 500, code 200 = try later: the cell waits 5 min, at most 6 times), idle 120 s. A cell starts only with MemAvailable >= 8 GB; below 3 GB, this script's QEMUs are stopped and nothing more
# starts. Usage: bash beh-dry.sh <tool:mode> ... (runs are named $PFX-<tool>-<mode>, PFX default af-dry).
set -u
cd ~/scratch/balistid-lab/lab2-autofetch || exit 2
sha256sum -c --quiet VSTUPY.sha256 || exit 3
BOOT=/usr/local/lib/lab-harness/boot_net.py
echo "dff73c3b83fad6816e72b926deb8f4283597e4538336f42b1350b83db3967ca9  $BOOT" | sha256sum -c --quiet || exit 3
A=$HOME/scratch/balistid-lab/telemetrie-20261220; BB=$HOME/scratch/balistid-lab/telemetrie-b-20261220; P=$PWD/vstupy-prev
files_of() {   # files_of <tool> <mode>
  case $1:$2 in
    codex:latest)      echo "$A/vstupy-codex/codex-0.179.0.tgz $A/vstupy-codex/codex-0.179.0-linux-x64.tgz" ;;
    claude:latest)     echo "$A/vstupy-claude/claude-code-2.1.353.tgz $A/vstupy-claude/claude-code-linux-x64-2.1.353.tgz" ;;
    gemini:latest)     echo "$A/vstupy-gemini/gemini-cli-0.74.1.tgz" ;;
    opencode:latest)   echo "$BB/vstupy-opencode/opencode-ai-1.19.6.tgz $BB/vstupy-opencode/opencode-linux-x64-1.19.6.tgz" ;;
    copilot:latest)    echo "$BB/vstupy-copilot/copilot-1.0.129.tgz $BB/vstupy-copilot/copilot-linux-x64-1.0.129.tgz $BB/vstupy-detectlibc/detect-libc-2.1.2.tgz" ;;
    codex:previous)    echo "$P/codex-0.178.0.tgz $P/codex-0.178.0-linux-x64.tgz" ;;
    claude:previous)   echo "$P/claude-code-2.1.352.tgz $P/claude-code-linux-x64-2.1.352.tgz" ;;
    claude:previous-native) echo "$P/claude-code-linux-x64-2.1.352.tgz" ;;
    gemini:previous)   echo "$P/gemini-cli-0.74.0.tgz" ;;
    opencode:previous) echo "$P/opencode-ai-1.19.5.tgz $P/opencode-linux-x64-1.19.5.tgz" ;;
    copilot:previous)  echo "$P/copilot-1.0.128.tgz $P/copilot-linux-x64-1.0.128.tgz $BB/vstupy-detectlibc/detect-libc-2.1.2.tgz" ;;
  esac
}
mem() { awk '/^MemAvailable/ {print $2}' /proc/meminfo; }
( while sleep 10; do
    if (( $(mem) < 3000000 )); then touch STOP; echo "=== MemAvailable $(mem) kB at $(date +%T): stopping the VMs"
      for p in $(cat /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/cgroup.procs); do
        [[ $(cat /proc/$p/comm 2>/dev/null) == qemu-system-x86 ]] && kill $p; done; break; fi
  done ) &
W=$!
for c in "$@"; do
  [[ -e STOP ]] && { echo "=== $c not started: STOP"; break; }
  until (( $(mem) >= 8000000 )); do [[ -e STOP ]] && break 2; sleep 30; done
  tool=${c%:*} mode=${c#*:} run=${PFX:-af-dry}-${c/:/-}
  f=$(files_of $tool $mode); [[ -n $f ]] || { echo "=== $c: unknown cell"; continue; }
  [[ -e disk-$run ]] && { echo "=== $run: disk-$run exists, skipped"; continue; }
  mkdir -p disk-$run && echo "$tool $mode 120" > disk-$run/cell
  cp $f $A/node-v22.24.0-linux-x64.tar.xz disk-$run/ || continue
  for try in 1 2 3 4 5 6; do
    echo "=== $run $(date +%T) lock 1 (try $try)"
    GWB_DIR=$HOME/scratch/balistid-lab/gwb-20261212 GWB_NONET=1 GWB_GROW=4 \
      flock -E 200 -w 500 /tmp/claude-1000/heavy.lock.1 /usr/bin/python3 -I $BOOT "$run" guest-fetch.sh disk-$run/*
    rc=$?; (( rc == 200 )) || break; echo "=== lock 1 busy (200), waiting 5 min"; sleep 300
    [[ -e STOP ]] && break 2
  done
  O=$HOME/scratch/balistid-lab/gwb-20261212/runs/$run/out/o
  echo "=== $run rc $rc $(date +%T): $(cat $O/FAIL.txt 2>/dev/null) control: $(tail -1 $O/control.txt 2>/dev/null) samples $(cat $O/session-samples.txt $O/rerun-samples.txt 2>/dev/null | tr '\n' ' ')"
  (( rc == 200 )) && { echo "=== lock 1 busy 6 times: stopping, try later"; break; }
done
kill $W 2>/dev/null
echo "=== done $(date +%T)"
