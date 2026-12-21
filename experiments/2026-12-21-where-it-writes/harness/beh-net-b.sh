#!/bin/bash
# Existing tool: systemd-run (https://systemd.io): it starts a unit, but does not check the locks or order the runs.
# where-it-writes, the nine counted runs with network, two at a time on heavy locks 0 and 1 (the operator's terminal;
# the proxy needs the deny file). Usage: bash beh-net-b.sh <idle seconds> <deny file> <tcg|kvm>.
# Second start, 21 Dec: the five cells the first start (beh-net.sh, 20 Dec) did not finish, as runs named
# xdg-<tool>-<mode>-b, with the accelerator given (recorded in each run's provenance and checked there).
# It may be started before the dry runs end: it waits until ZAMEK.sha256 (the prediction) exists and checks, and gives
# up on a STOP or NET-CANCEL file or after 12 h. Everything that runs, on the host or in the VM, is pinned here:
# boot-xdg.py (codex-daemon's boot-cdw.py without its 22:25 end), proxy.py, guest-xdg.sh and VSTUPY.sha256 (which
# pins every tarball) are checked against the sums below before every boot; the VM gets an explicit list of files
# and a cell this script writes itself, into a run folder that must not exist yet; and the whole script is read
# before it starts (main), so a later edit of any file changes nothing that runs. A run starts only with MemAvailable >= 8 GB; below 3 GB during a run, every VM of this
# script is stopped and nothing more starts.
main() {
set -u
cd ~/scratch/balistid-lab/xdg-20261220 || exit 2
local IDLE=$1 DENY=$2 ACC=${3:-}
[[ $ACC == tcg || $ACC == kvm ]] || { echo "accelerator must be tcg or kvm"; exit 2; }
[[ $IDLE =~ ^[0-9]+$ ]] && (( IDLE >= 300 && IDLE <= 1200 )) || { echo "idle must be 300..1200 s"; exit 2; }
grep -q '/32$' "$DENY" || { echo "the deny file has no /32 line"; exit 2; }
local C=$HOME/scratch/balistid-lab/codex-daemon-20261218
local BOOT=$PWD/boot-xdg.py BOOT_SUM=e53605887477d77e75b2f3db46ed0f5da23b66f426695b3c71601a40a878eaf5
local PROXY=$C/proxy.py PROXY_SUM=22c2dce4bd3a5be4bfbf858f2fd995fe2d78e8681a80617c64e5720fc50f250d
local GUEST_SUM=b0bb9cc018bf56f609976d963a6de6d7906cf8f88eb5cd2d68576b981127b7bf
local INPUTS_SUM=b9737d524b343430a322b9af666f255107acb7f082030e140cb4e3f1057b19af
pinned() { printf '%s  %s\n' "$BOOT_SUM" "$BOOT" "$PROXY_SUM" "$PROXY" "$GUEST_SUM" guest-xdg.sh \
    "$INPUTS_SUM" VSTUPY.sha256 | sha256sum -c --quiet && sha256sum -c --quiet VSTUPY.sha256; }
pinned || { echo "a pinned file differs"; exit 3; }
local until=$(( $(date +%s) + 12 * 3600 ))
echo "=== waiting for ZAMEK.sha256 from $(date +%T)"
until [[ -f ZAMEK.sha256 ]] && sha256sum -c --quiet ZAMEK.sha256; do
  [[ -e STOP || -e NET-CANCEL ]] && { echo "=== $(date +%T): STOP or NET-CANCEL, nothing started"; exit 4; }
  (( $(date +%s) < until )) || { echo "=== $(date +%T): no lock in 12 h, nothing started"; exit 4; }
  sleep 60
done
echo "=== lock found $(date +%T)"; cat ZAMEK.sha256
local A=$HOME/scratch/balistid-lab/telemetrie-20261220 BB=$HOME/scratch/balistid-lab/telemetrie-b-20261220
files_of() {
  case $1 in
    codex)    echo "$A/vstupy-codex/codex-0.179.0.tgz $A/vstupy-codex/codex-0.179.0-linux-x64.tgz" ;;
    claude)   echo "$A/vstupy-claude/claude-code-2.1.353.tgz $A/vstupy-claude/claude-code-linux-x64-2.1.353.tgz" ;;
    gemini)   echo "$A/vstupy-gemini/gemini-cli-0.74.1.tgz" ;;
    opencode) echo "$BB/vstupy-opencode/opencode-ai-1.19.6.tgz $BB/vstupy-opencode/opencode-linux-x64-1.19.6.tgz" ;;
    copilot)  echo "$BB/vstupy-copilot/copilot-1.0.129.tgz $BB/vstupy-copilot/copilot-linux-x64-1.0.129.tgz $BB/vstupy-detectlibc/detect-libc-2.1.2.tgz" ;;
  esac
}
mem() { awk '/^MemAvailable/ {print $2}' /proc/meminfo; }
lane() {   # lane <lock number> <tool:mode> ...
  local n=$1; shift
  for c in "$@"; do
    local tool=${c%:*} mode=${c#*:} run=xdg-${c/:/-}-b
    [[ -e STOP ]] && { echo "=== $run not started: STOP"; return; }
    until (( $(mem) >= 8000000 )); do [[ -e STOP ]] && return; sleep 30; done
    pinned || { echo "=== $run not started: a pinned file changed"; touch STOP; return; }
    [[ -e disk-$run || -e cells/$run ]] && { echo "=== $run not started: disk-$run or cells/$run exists"; touch STOP; return; }
    mkdir -p cells disk-$run && echo "$tool $mode $IDLE" > cells/$run && echo "$tool $mode $IDLE" > disk-$run/cell
    local f list=""; for f in $(files_of $tool) $A/node-v22.24.0-linux-x64.tar.xz; do cp "$f" disk-$run/ && list+=" disk-$run/${f##*/}"; done
    list+=" disk-$run/cell"
    # what boot-xdg.py recorded as booted must be the pinned files; otherwise the run is invalid and nothing more starts
    local want="accel $( [[ $ACC == kvm ]] && echo kvm || echo tcg,thread=multi )"$'\n'"gwb.sh sha256 $GUEST_SUM"$'\n'"cell sha256 $(printf '%s\n' "$tool $mode $IDLE" | sha256sum | cut -c1-64)"
    for f in $(files_of $tool) $A/node-v22.24.0-linux-x64.tar.xz; do
      want+=$'\n'"${f##*/} sha256 $(awk -v f="$f" '$2 == f {print $1}' VSTUPY.sha256)"; done
    echo "=== $run $(date +%T) lock $n"
    GWB_DIR=$HOME/scratch/balistid-lab/gwb-20261212 GWB_GROW=4 GWB_DENY=$DENY GWB_FWD=$PROXY GWB_ACCEL=$ACC \
      GWB_LOCK=/tmp/claude-1000/heavy.lock.$n python3 -I $BOOT "$run" guest-xdg.sh $list
    local rc=$? R=$HOME/scratch/balistid-lab/gwb-20261212/runs/$run
    echo "=== $run rc $rc $(date +%T) $(cat $R/out/o/FAIL.txt 2>/dev/null)"
    while read -r line; do grep -qxF "$line" $R/provenance.txt || { echo "=== $run INVALID: provenance lacks '$line'";
      echo "provenance differs from the pinned files" > $R/INVALID.txt; touch STOP; return; }; done <<< "$want"
    [[ -e $R/out/o/FAIL.txt || ! -f $R/out/o/snap/C/t.txt ]] && { echo "=== $run failed or unfinished: nothing more starts";
      touch STOP; return; }
  done
}
( while sleep 10; do
    if (( $(mem) < 3000000 )); then touch STOP; echo "=== MemAvailable $(mem) kB at $(date +%T): stopping the VMs"
      pkill -f 'qemu-system.*xdg-'; break; fi
  done ) &
local W=$!
# the first run in each lane is also the first on this accelerator: a FAIL or an INVALID there stops the rest
lane 0 gemini:var copilot:var opencode:xdg &
local L0=$!
lane 1 gemini:xdg copilot:xdg &
local L1=$!
wait $L0 $L1; kill $W 2>/dev/null
echo "=== done $(date +%T)"
}
main "$@"; exit
