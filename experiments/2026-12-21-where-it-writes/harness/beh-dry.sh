#!/bin/bash
# Existing tool: systemd-run (https://systemd.io): it starts a unit, but does not check the locks or order the runs.
# where-it-writes, offline dry runs (no network device, not counted): does each mode start the tool and leave an
# inventory? Two boots at once, on heavy locks 0 and 1, idle 120 s, row 17's boot.py from main. A cell starts only
# with MemAvailable >= 8 GB; below 3 GB during a run, every VM of this script is stopped and nothing more starts.
# Claude Code is left out: it cannot start offline (seen in telemetry-off's dry run).
set -u
cd ~/scratch/balistid-lab/xdg-20261220 || exit 2
sha256sum -c ZAMEK.dry.sha256 && sha256sum -c VSTUPY.sha256 || exit 3
B=$HOME/Projects/balistid-lab/experiments/2026-12-12-green-while-blind/harness/boot.py
git -C ~/Projects/balistid-lab show origin/main:experiments/2026-12-12-green-while-blind/harness/boot.py | cmp - "$B" || { echo "boot.py is not main's"; exit 4; }
A=$HOME/scratch/balistid-lab/telemetrie-20261220; BB=$HOME/scratch/balistid-lab/telemetrie-b-20261220
files_of() {
  case $1 in
    codex)    echo "$A/vstupy-codex/codex-0.179.0.tgz $A/vstupy-codex/codex-0.179.0-linux-x64.tgz" ;;
    claude)   echo "$A/vstupy-claude/claude-code-2.1.353.tgz $A/vstupy-claude/claude-code-linux-x64-2.1.353.tgz" ;;
    gemini)   echo "$A/vstupy-gemini/gemini-cli-0.74.1.tgz" ;;
    opencode) echo "$BB/vstupy-opencode/opencode-ai-1.19.6.tgz $BB/vstupy-opencode/opencode-linux-x64-1.19.6.tgz" ;;
    copilot)  echo "$BB/vstupy-copilot/copilot-1.0.129.tgz $BB/vstupy-copilot/copilot-linux-x64-1.0.129.tgz $BB/vstupy-detectlibc/detect-libc-2.1.2.tgz" ;;
  esac
}
lane() {   # lane <lock number> <tool:mode> ...
  local n=$1; shift
  for c in "$@"; do
    [[ -e STOP ]] && { echo "=== $c not started: STOP"; return; }
    until (( $(mem) >= 8000000 )); do [[ -e STOP ]] && return; sleep 30; done
    local tool=${c%:*} mode=${c#*:} run=xdg-dry-${c/:/-}
    mkdir -p disk-$run cells && echo "$tool $mode 120" > cells/$run
    cp $(files_of $tool) $A/node-v22.24.0-linux-x64.tar.xz disk-$run/ && cp cells/$run disk-$run/cell
    echo "=== $run $(date +%T) lock $n"
    GWB_DIR=$HOME/scratch/balistid-lab/gwb-20261212 GWB_NONET=1 GWB_GROW=4 GWB_LOCK=/tmp/claude-1000/heavy.lock.$n \
      python3 -I "$B" "$run" guest-xdg.sh disk-$run/*
    local O=$HOME/scratch/balistid-lab/gwb-20261212/runs/$run/out/o
    echo "=== $run rc $? $(date +%T): $(cat $O/FAIL.txt 2>/dev/null) samples $(cat $O/tool-samples.txt 2>/dev/null)"
  done
}
mem() { awk '/^MemAvailable/ {print $2}' /proc/meminfo; }
( while sleep 10; do
    if (( $(mem) < 3000000 )); then touch STOP; echo "=== MemAvailable $(mem) kB at $(date +%T): stopping the VMs"
      pkill -f 'qemu-system.*xdg-dry'; break; fi
  done ) &
W=$!
lane 0 gemini:var codex:xdg copilot:xdg &
L0=$!
lane 1 opencode:xdg copilot:var &
L1=$!
wait $L0 $L1; kill $W 2>/dev/null
