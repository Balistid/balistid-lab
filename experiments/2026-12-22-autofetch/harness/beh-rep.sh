#!/bin/bash
# Existing tool: systemd-run (https://systemd.io): it starts a unit, but does not check the locks or order the runs.
# autofetch, REPEATS (r2, r3) of the four cells in which an update was possible, made from beh-net.sh (locked, unchanged).
# It waits until the unit af-net has ended with "=== done". Below, the text of beh-net.sh:
# autofetch, the 11 counted runs with network, one at a time on heavy lock 1 (the operator's terminal; the proxy needs
# the deny file). Usage: bash beh-net.sh <idle seconds> <deny file> <tcg|kvm>. Runs are named af-<tool>-<mode>.
# It may be started before everything is locked: it waits until ZAMEK.sha256 exists and checks, and gives up on a STOP
# or NET-CANCEL file or after 12 h. Everything that runs, on the host or in the VM, is pinned here: the installed
# harness (/usr/local/lib/lab-harness: boot_net.py and proxy.py), guest-fetch.sh and VSTUPY.sha256 (which pins every
# tarball) are checked before every boot; the VM gets an explicit list of files and a cell this script writes itself,
# into a run folder that must not exist yet; the whole script is read before it starts (main). Before each boot the
# registry's dist-tags of the tool are saved (cells/<run>.dist-tags.json), so a moved `latest` shows. A run starts only
# with MemAvailable >= 8 GB; below 3 GB during a run, this script's QEMUs are stopped and nothing more starts. When
# lock 1 is busy (flock -E 200 -w 500, before the harness creates the run folder), the cell waits 10 min and is
# retried under its own name, at most 6 times.
main() {
set -u
cd ~/scratch/balistid-lab/lab2-autofetch || exit 2
local IDLE=$1 DENY=$2 ACC=${3:-}
[[ $ACC == tcg || $ACC == kvm ]] || { echo "accelerator must be tcg or kvm"; exit 2; }
[[ $IDLE =~ ^[0-9]+$ ]] && (( IDLE >= 300 && IDLE <= 900 )) || { echo "idle must be 300..900 s"; exit 2; }
grep -q '/32$' "$DENY" || { echo "the deny file has no /32 line"; exit 2; }
local BOOT=/usr/local/lib/lab-harness/boot_net.py BOOT_SUM=dff73c3b83fad6816e72b926deb8f4283597e4538336f42b1350b83db3967ca9
local PROXY=/usr/local/lib/lab-harness/proxy.py PROXY_SUM=175f184434065210e88703b3c911e5cdd42981a49162f99635a9ae1adbafc0a9
local GUEST_SUM=73996f6709b751c0b3e218ca6e922cfd660a910666aafdaa2936e700e2ba8933
local INPUTS_SUM=d8a13eb88d7edb1d49352c20fb34a0420548f171dc193659425dbdc244a12b6b
pinned() { printf '%s  %s\n' "$BOOT_SUM" "$BOOT" "$PROXY_SUM" "$PROXY" "$GUEST_SUM" guest-fetch.sh \
    "$INPUTS_SUM" VSTUPY.sha256 | sha256sum -c --quiet && sha256sum -c --quiet VSTUPY.sha256; }
pinned || { echo "a pinned file differs"; exit 3; }
while systemctl --user is-active -q af-net; do sleep 30; done
journalctl --user -u af-net -o cat --no-pager | grep -q '^=== done' || { echo "=== af-net did not end with done, nothing started"; exit 5; }
[[ -e STOP ]] && { echo "=== STOP exists, nothing started"; exit 4; }
local until=$(( $(date +%s) + 12 * 3600 ))
echo "=== waiting for ZAMEK.sha256 from $(date +%T)"
until [[ -f ZAMEK.sha256 ]] && sha256sum -c --quiet ZAMEK.sha256; do
  [[ -e STOP || -e NET-CANCEL ]] && { echo "=== $(date +%T): STOP or NET-CANCEL, nothing started"; exit 4; }
  (( $(date +%s) < until )) || { echo "=== $(date +%T): no lock in 12 h, nothing started"; exit 4; }
  sleep 60
done
echo "=== lock found $(date +%T)"; cat ZAMEK.sha256
local A=$HOME/scratch/balistid-lab/telemetrie-20261220 BB=$HOME/scratch/balistid-lab/telemetrie-b-20261220 P=$PWD/vstupy-prev
files_of() {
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
pkg_of() { case $1 in codex) echo @openai%2fcodex ;; claude) echo @anthropic-ai%2fclaude-code ;;
  gemini) echo @google%2fgemini-cli ;; opencode) echo opencode-ai ;; copilot) echo @github%2fcopilot ;; esac; }
mem() { awk '/^MemAvailable/ {print $2}' /proc/meminfo; }
one() {   # one <tool:mode>: boots it, retrying while lock 1 is busy; returns 0 when a VM ran
  local c=$1 tool=${1%:*} mode=${1#*:} base=af-$N-${1/:/-} run try
  for try in 1 2 3 4 5 6; do
    run=$base
    [[ -e STOP ]] && { echo "=== $run not started: STOP"; return 1; }
    until (( $(mem) >= 8000000 )); do [[ -e STOP ]] && return 1; sleep 30; done
    pinned || { echo "=== $run not started: a pinned file changed"; touch STOP; return 1; }
    (( try == 1 )) && [[ -e disk-$run || -e cells/$run ]] && { echo "=== $run not started: disk-$run or cells/$run exists"; touch STOP; return 1; }
    mkdir -p cells disk-$run && echo "$tool $mode $IDLE" > cells/$run && echo "$tool $mode $IDLE" > disk-$run/cell
    curl -fsS --max-time 60 -H 'Accept: application/vnd.npm.install-v1+json' "https://registry.npmjs.org/$(pkg_of $tool)" \
      | python3 -I -c 'import json, sys, time; d = json.load(sys.stdin); print(json.dumps({"at": int(time.time()), "latest": d["dist-tags"]["latest"], "dist-tags": {k: v for k, v in d["dist-tags"].items() if not k.startswith("release-")}}))' \
      > cells/$run.dist-tags.json || echo "=== $run: dist-tags not saved"
    local f list=""
    for f in $(files_of $tool $mode) $A/node-v22.24.0-linux-x64.tar.xz; do
      (( try == 1 )) && { cp "$f" disk-$run/ || { echo "=== $run: copy failed"; touch STOP; return 1; }; }
      list+=" disk-$run/${f##*/}"; done
    list+=" disk-$run/cell"
    local want="accel $( [[ $ACC == kvm ]] && echo kvm || echo tcg,thread=multi )"$'\n'"gwb.sh sha256 $GUEST_SUM"$'\n'"cell sha256 $(printf '%s\n' "$tool $mode $IDLE" | sha256sum | cut -c1-64)"
    for f in $(files_of $tool $mode) $A/node-v22.24.0-linux-x64.tar.xz; do
      want+=$'\n'"${f##*/} sha256 $(awk -v f="$f" '$2 == f {print $1}' VSTUPY.sha256)"; done
    echo "=== $run $(date +%T) lock 1 (try $try)"
    GWB_DIR=$HOME/scratch/balistid-lab/gwb-20261212 GWB_GROW=4 GWB_DENY=$DENY GWB_FWD=$PROXY GWB_ACCEL=$ACC \
      flock -E 200 -w 500 /tmp/claude-1000/heavy.lock.1 /usr/bin/python3 -I $BOOT "$run" guest-fetch.sh $list
    local rc=$? R=$HOME/scratch/balistid-lab/gwb-20261212/runs/$run
    if (( rc == 200 )) && [[ ! -e $R ]]; then echo "=== $run: lock 1 busy (200), no VM started; waiting 10 min"; sleep 600; continue; fi
    echo "=== $run rc $rc $(date +%T) $(cat $R/out/o/FAIL.txt 2>/dev/null)"
    while read -r line; do grep -qxF "$line" $R/provenance.txt || { echo "=== $run INVALID: provenance lacks '$line'";
      echo "provenance differs from the pinned files" > $R/INVALID.txt; touch STOP; return 1; }; done <<< "$want"
    if [[ -e $R/out/o/FAIL.txt ]] || ! grep -q '^done ' $R/out/o/phases.txt 2>/dev/null; then
      echo "=== $run failed or unfinished: nothing more starts"; touch STOP; return 1; fi
    return 0
  done
  echo "=== $base: lock 1 busy 6 times, nothing more starts"; touch STOP; return 1
}
( while sleep 10; do
    if (( $(mem) < 3000000 )); then touch STOP; echo "=== MemAvailable $(mem) kB at $(date +%T): stopping the VMs"
      for p in $(cat /sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)/cgroup.procs); do
        [[ $(cat /proc/$p/comm 2>/dev/null) == qemu-system-x86 ]] && kill $p; done; break; fi
  done ) &
local W=$! c
# previous first (the open question), the most informative first; a FAIL or INVALID stops the rest
for N in r2 r3; do
  for c in copilot:previous gemini:previous claude:previous-native claude:previous; do
    one $c || break 2
  done
done
kill $W 2>/dev/null
echo "=== done $(date +%T)"
}
main "$@"; exit
