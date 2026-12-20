#!/bin/bash
# Existing tool: systemd-run (https://systemd.io): it starts a unit, but does not check the locks or order the runs.
# telemetry-off, the six counted runs with network, one after another (the operator's terminal; the proxy needs the deny file).
# Usage: bash beh-net.sh <idle seconds> <deny file>. Each boot goes through codex-daemon's boot-cdw.py (row 17's boot.py
# + the opt-in proxy), which ends every VM by 22:25 at the latest; a run that would not finish by then is not started.
set -u
cd ~/scratch/balistid-lab/telemetrie-20261220 || exit 2
IDLE=$1; DENY=$2
[[ $IDLE =~ ^[0-9]+$ ]] && (( IDLE >= 600 && IDLE <= 7200 )) || { echo "idle must be 600..7200 s"; exit 2; }
grep -q '/32$' "$DENY" || { echo "the deny file has no /32 line"; exit 2; }
sha256sum -c ZAMEK.sha256 && sha256sum -c VSTUPY.sha256 || exit 3
C=$HOME/scratch/balistid-lab/codex-daemon-20261218
(cd $C && sha256sum -c BEH-v4.sha256) || exit 3   # boot-cdw.py and proxy.py as reviewed for codex-daemon
mkdir -p cells
# claude first: its liveness pattern is the one not yet seen on a live process, so a wrong pattern fails in minutes
for cellspec in "claude default" "codex default" "codex off" "claude off" "gemini default" "gemini off"; do
  set -- $cellspec; tool=$1; mode=$2; run=tele-$tool-$mode; cell=cells/$run
  left=$(( $(date -d '22:25' +%s) - $(date +%s) ))
  (( left > IDLE + 1200 )) || { echo "=== $run not started: $left s to 22:25"; continue; }
  [[ -e $cell ]] || echo "$tool $mode $IDLE" > $cell
  case $tool in
    codex)  files="vstupy-codex/codex-0.179.0.tgz vstupy-codex/codex-0.179.0-linux-x64.tgz" ;;
    claude) files="vstupy-claude/claude-code-2.1.353.tgz vstupy-claude/claude-code-linux-x64-2.1.353.tgz" ;;
    gemini) files="vstupy-gemini/gemini-cli-0.74.1.tgz" ;;
  esac
  mkdir -p disk-$run && cp $files node-v22.24.0-linux-x64.tar.xz disk-$run/ && cp $cell disk-$run/cell
  echo "=== $run $(date +%T)"
  GWB_DIR=$HOME/scratch/balistid-lab/gwb-20261212 GWB_GROW=4 GWB_DENY=$DENY GWB_FWD=$C/proxy.py \
    GWB_LOCK=/tmp/claude-1000/heavy.lock.0 python3 -I $C/boot-cdw.py "$run" guest-tele.sh disk-$run/*
  echo "=== $run rc $? $(date +%T)"
  cat $HOME/scratch/balistid-lab/gwb-20261212/runs/$run/out/o/FAIL.txt 2>/dev/null
done
